import json
import re
from typing import Any

import httpx
from shapely.geometry import Polygon, shape


HAIFA_MASTER_PLAN_URL = (
    "https://gisserver.haifa.muni.il/arcgiswebadaptor/rest/services/"
    "PublicSite/Haifa_Eng_Public/MapServer/36/query"
)
GOV_RENEWAL_RESOURCE_ID = "f65a0daf-f737-49c5-9424-d378d52104f5"
GOV_RENEWAL_DATASTORE_URL = "https://data.gov.il/api/3/action/datastore_search"
GOV_RENEWAL_DATASET_URL = "https://data.gov.il/he/datasets/ministry_of_housing/urban_renewal/f65a0daf-f737-49c5-9424-d378d52104f5"
MIN_INTERSECTION_RATIO = 0.01


OFFICIAL_MASTER_PLAN_SNAPSHOTS: dict[str, list[dict[str, Any]]] = {
    "חיפה": [
        {
            "source_url": HAIFA_MASTER_PLAN_URL,
            "source_name": "Haifa municipal GIS - התחדשות עירונית",
            "source_updated_at": None,
            "attributes": {
                "OBJECTID_1": 7,
                "Projec_Nam": "קרית חיים מערבית חפ/2390 תכנית אב להתחדשות עירונית",
                "Cat_Gis": "תכנית אב",
                "Route": "תכניות אב",
                "Sata_Made": " ",
                "status": "203-תכנית אושרה בועדה המקומית",
            },
            "polygon": {
                "type": "Polygon",
                "coordinates": [[
                    [35.04990731133245, 32.8322231652304],
                    [35.05392757695404, 32.836876836036154],
                    [35.05607042734995, 32.83983854425386],
                    [35.06112353317268, 32.8366042045172],
                    [35.06503815512238, 32.834250029645204],
                    [35.064717084870175, 32.833673829738935],
                    [35.064103606142325, 32.832001473335154],
                    [35.063648148587774, 32.830571191135505],
                    [35.06280469972486, 32.82787437101787],
                    [35.06243819827074, 32.82734909668778],
                    [35.06187375143696, 32.82691902186671],
                    [35.06125264625867, 32.826584311859804],
                    [35.060631468877624, 32.826297310701385],
                    [35.05953446202435, 32.82599611502591],
                    [35.04990731133245, 32.8322231652304],
                ]],
            },
        }
    ],
    "קריית ביאליק": [],
}


EXTERNAL_DEVELOPER_PROJECT_EVIDENCE: dict[tuple[str, str, str], dict[str, Any]] = {
    ("דגניה", "10", "חיפה"): {
        "name": "דגניה 4-12",
        "status": "דיווח תקשורתי על פרויקט פינוי-בינוי",
        "plan_number": None,
        "existing_units": 96,
        "proposed_units": 376,
        "developer": "אזורים",
        "source_name": "וואלה נדל״ן",
        "source_url": "https://nadlan.walla.co.il/item/3691878",
        "source_updated_at": None,
        "confidence": 0.46,
        "evidence_note": "המקור מתאר פעילות יזמית בדגניה 4-12; אין GIS רשמי ברמת פרויקט יזמי.",
    },
    ("הקיבוצים", "27", "חיפה"): {
        "name": "פרויקט הקיבוצים חיפה",
        "status": "דיווח תקשורתי על פרויקט התחדשות",
        "plan_number": None,
        "existing_units": "unverified",
        "proposed_units": "unverified",
        "developer": "שדה קוזיה",
        "source_name": "כלכליסט",
        "source_url": "https://www.calcalist.co.il/article/hyzgg23u11x",
        "source_updated_at": None,
        "confidence": 0.38,
        "evidence_note": "המקור מציין פרויקט הקיבוצים חיפה; אין polygon רשמי או טווח כתובות מאומת בשלב זה.",
    },
}


def blank_layer(reason: str, source_url: str | None = None) -> dict[str, Any]:
    return {
        "found": False,
        "name": None,
        "status": "לא נמצא בשכבה הרשמית שנבדקה",
        "plan_number": None,
        "source": {
            "name": "Official layer checked",
            "url": source_url,
            "confidence": 0.0,
            "retrieved_from": "live" if source_url else "not_run",
        }
        if source_url
        else None,
        "source_updated_at": None,
        "confidence": 0.0,
        "intersection_ratio": 0.0,
        "evidence": [],
        "reason": reason,
    }


def polygon_from_geojson(geometry: dict[str, Any]) -> Polygon:
    return shape(geometry)


def intersection_ratio(parcel_polygon: dict[str, Any], renewal_polygon: dict[str, Any]) -> float:
    parcel = polygon_from_geojson(parcel_polygon)
    renewal = polygon_from_geojson(renewal_polygon)
    if parcel.is_empty or renewal.is_empty or parcel.area == 0:
        return 0.0
    intersection = parcel.intersection(renewal)
    if intersection.is_empty or intersection.area == 0:
        return 0.0
    return round(intersection.area / parcel.area, 4)


def confidence_for_spatial_match(ratio: float, retrieved_from: str, has_plan_or_project: bool) -> float:
    source_authority = 0.35
    exact_spatial_match = 0.25 if ratio >= 0.99 else 0.18
    ratio_score = min(ratio, 1.0) * 0.2
    recency = 0.08
    plan_match = 0.07 if has_plan_or_project else 0.0
    corroboration = 0.0
    live_bonus = 0.05 if retrieved_from == "live" else 0.0
    return round(min(0.99, source_authority + exact_spatial_match + ratio_score + recency + plan_match + corroboration + live_bonus), 2)


def extract_plan_number(attributes: dict[str, Any]) -> str | None:
    explicit = str(attributes.get("Sata_Made") or "").strip()
    if explicit:
        return explicit
    project_name = str(attributes.get("Projec_Nam") or "")
    match = re.search(r"חפ/\d+", project_name)
    return match.group(0) if match else None


def evidence_item(
    layer: str,
    source_type: str,
    source_name: str,
    source_url: str,
    confidence: float,
    retrieved_from: str,
    spatial_evidence: bool,
) -> dict[str, Any]:
    return {
        "field": layer,
        "source_type": source_type,
        "source_name": source_name,
        "source_url": source_url,
        "confidence": confidence,
        "retrieved_from": retrieved_from,
        "spatial_evidence": spatial_evidence,
    }


def master_plan_payload(feature: dict[str, Any], ratio: float, retrieved_from: str) -> dict[str, Any]:
    attributes = feature["attributes"]
    name = str(attributes.get("Projec_Nam") or "").replace("\xa0", " ").strip() or None
    status = str(attributes.get("status") or "").strip() or "unverified"
    plan_number = extract_plan_number(attributes)
    confidence = confidence_for_spatial_match(ratio, retrieved_from, bool(name or plan_number))
    source_url = feature["source_url"]
    source_name = feature.get("source_name", "Haifa municipal GIS - התחדשות עירונית")
    return {
        "found": True,
        "name": name,
        "status": status,
        "plan_number": plan_number,
        "source": {
            "name": source_name,
            "url": source_url,
            "confidence": confidence,
            "retrieved_from": retrieved_from,
        },
        "source_updated_at": feature.get("source_updated_at"),
        "confidence": confidence,
        "intersection_ratio": ratio,
        "spatially_verified": True,
        "spatial_evidence": {
            "method": "parcel_polygon_intersects_master_plan_polygon",
            "min_intersection_ratio": MIN_INTERSECTION_RATIO,
            "source_object_id": attributes.get("OBJECTID_1"),
        },
        "evidence": [
            evidence_item(
                "urban_renewal.master_plan",
                "official_municipal_gis",
                source_name,
                source_url,
                confidence,
                retrieved_from,
                True,
            )
        ],
    }


def official_complex_payload(record: dict[str, Any], confidence: float, retrieved_from: str) -> dict[str, Any]:
    source_url = GOV_RENEWAL_DATASET_URL
    return {
        "found": True,
        "name": clean(record.get("ShemMitcham")),
        "status": clean(record.get("Status")) or "unverified",
        "plan_number": clean(record.get("MisparTochnit")),
        "source": {
            "name": "Government Urban Renewal Dataset",
            "url": source_url,
            "confidence": confidence,
            "retrieved_from": retrieved_from,
        },
        "source_updated_at": "2026-08-15",
        "confidence": confidence,
        "intersection_ratio": 0.0,
        "spatially_verified": False,
        "existing_units": clean(record.get("YachadKayam")) or "unverified",
        "proposed_units": record.get("YachadMutza") or "unverified",
        "developer": "unverified",
        "government_complex_id": record.get("MisparMitham"),
        "map_link": clean(record.get("KishurLaMapa")),
        "evidence": [
            evidence_item(
                "urban_renewal.official_complex",
                "official_government_dataset",
                "Government Urban Renewal Dataset",
                source_url,
                confidence,
                retrieved_from,
                False,
            )
        ],
    }


def developer_project_payload(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "found": True,
        "name": item["name"],
        "status": item["status"],
        "plan_number": item["plan_number"],
        "source": {
            "name": item["source_name"],
            "url": item["source_url"],
            "confidence": item["confidence"],
            "retrieved_from": "external_snapshot",
        },
        "source_updated_at": item["source_updated_at"],
        "confidence": item["confidence"],
        "intersection_ratio": 0.0,
        "spatially_verified": False,
        "existing_units": item["existing_units"],
        "proposed_units": item["proposed_units"],
        "developer": item["developer"],
        "evidence": [
            evidence_item(
                "urban_renewal.developer_project",
                "external_report",
                item["source_name"],
                item["source_url"],
                item["confidence"],
                "external_snapshot",
                False,
            )
            | {"note": item["evidence_note"]}
        ],
    }


def clean(value: Any) -> Any:
    if isinstance(value, str):
        return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()
    return value


def query_haifa_master_plan(parcel_polygon: dict[str, Any], timeout: float = 10.0) -> list[dict[str, Any]] | None:
    geometry = {"rings": parcel_polygon["coordinates"], "spatialReference": {"wkid": 4326}}
    params = {
        "f": "json",
        "geometry": json.dumps(geometry, ensure_ascii=False),
        "geometryType": "esriGeometryPolygon",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": "4326",
    }
    try:
        response = httpx.get(HAIFA_MASTER_PLAN_URL, params=params, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    features = []
    for feature in response.json().get("features", []):
        rings = feature.get("geometry", {}).get("rings", [])
        if not rings:
            continue
        features.append(
            {
                "source_url": HAIFA_MASTER_PLAN_URL,
                "source_name": "Haifa municipal GIS - התחדשות עירונית",
                "source_updated_at": None,
                "attributes": feature.get("attributes", {}),
                "polygon": {"type": "Polygon", "coordinates": rings},
            }
        )
    return features


def query_government_complexes(city: str, plan_number: str | None, timeout: float = 10.0) -> list[dict[str, Any]] | None:
    if not plan_number:
        return []
    payload = {"resource_id": GOV_RENEWAL_RESOURCE_ID, "q": plan_number, "limit": 10}
    try:
        response = httpx.post(GOV_RENEWAL_DATASTORE_URL, json=payload, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    records = response.json().get("result", {}).get("records", [])
    return [
        record
        for record in records
        if clean(record.get("Yeshuv")) == city and clean(record.get("MisparTochnit")) == plan_number
    ]


def snapshot_master_plan_features(city: str) -> list[dict[str, Any]]:
    return OFFICIAL_MASTER_PLAN_SNAPSHOTS.get(city, [])


def resolve_master_plan(address_resolution: dict[str, Any], use_live_sources: bool) -> dict[str, Any]:
    components = address_resolution["components"]
    parcel = address_resolution["parcel_resolution"]
    if parcel["status"] != "verified" or not parcel.get("polygon"):
        return blank_layer("no_verified_parcel_polygon", source_url=HAIFA_MASTER_PLAN_URL if components["city"] == "חיפה" else None)

    features = None
    retrieved_from = "live"
    if use_live_sources and components["city"] == "חיפה":
        features = query_haifa_master_plan(parcel["polygon"])
    if features is None:
        features = snapshot_master_plan_features(components["city"])
        retrieved_from = "official_snapshot"

    matches = []
    for feature in features:
        ratio = intersection_ratio(parcel["polygon"], feature["polygon"])
        if ratio > MIN_INTERSECTION_RATIO:
            matches.append((ratio, feature))
    if not matches:
        return blank_layer("not_found_in_checked_master_plan_layer", source_url=HAIFA_MASTER_PLAN_URL if components["city"] == "חיפה" else None)

    matches.sort(key=lambda item: item[0], reverse=True)
    ratio, best = matches[0]
    return master_plan_payload(best, ratio, retrieved_from)


def resolve_official_complex(components: dict[str, str], master_plan: dict[str, Any], use_live_sources: bool) -> dict[str, Any]:
    plan_number = master_plan.get("plan_number") if master_plan.get("found") else None
    records = query_government_complexes(components["city"], plan_number) if use_live_sources else None
    retrieved_from = "live"
    if records is None:
        records = []
        retrieved_from = "official_snapshot"
    if not records:
        return blank_layer("not_found_in_government_urban_renewal_dataset", source_url=GOV_RENEWAL_DATASET_URL)
    return official_complex_payload(records[0], confidence=0.62 if retrieved_from == "live" else 0.55, retrieved_from=retrieved_from)


def resolve_developer_project(components: dict[str, str]) -> dict[str, Any]:
    key = (components["street"], components["house_number"], components["city"])
    item = EXTERNAL_DEVELOPER_PROJECT_EVIDENCE.get(key)
    if not item:
        return blank_layer("not_found_in_checked_developer_sources")
    return developer_project_payload(item)


def compatibility_summary(master_plan: dict[str, Any], official_complex: dict[str, Any], developer_project: dict[str, Any]) -> dict[str, Any]:
    preferred = developer_project if developer_project["found"] else official_complex if official_complex["found"] else master_plan
    found = bool(master_plan["found"] or official_complex["found"] or developer_project["found"])
    return {
        "found": found,
        "project_name": preferred.get("name"),
        "status": preferred.get("status") if found else "לא נמצא בשכבה הרשמית שנבדקה",
        "plan_number": preferred.get("plan_number"),
        "existing_units": preferred.get("existing_units", "unverified") if found else None,
        "proposed_units": preferred.get("proposed_units", "unverified") if found else None,
        "developer": preferred.get("developer", "unverified") if found else None,
        "source": preferred.get("source"),
        "source_updated_at": preferred.get("source_updated_at"),
        "confidence": preferred.get("confidence", 0.0),
        "intersection_ratio": preferred.get("intersection_ratio", 0.0),
        "spatially_verified": preferred.get("spatially_verified", False),
        "spatial_evidence": preferred.get("spatial_evidence"),
        "evidence": master_plan.get("evidence", []) + official_complex.get("evidence", []) + developer_project.get("evidence", []),
    }


def resolve_urban_renewal(address_resolution: dict[str, Any], use_live_sources: bool = True) -> dict[str, Any]:
    components = address_resolution["components"]
    master_plan = resolve_master_plan(address_resolution, use_live_sources)
    official_complex = resolve_official_complex(components, master_plan, use_live_sources)
    developer_project = resolve_developer_project(components)
    result = compatibility_summary(master_plan, official_complex, developer_project)
    result["master_plan"] = master_plan
    result["official_complex"] = official_complex
    result["developer_project"] = developer_project
    return result
