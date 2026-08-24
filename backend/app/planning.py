import json
import re
from typing import Any

import httpx
from shapely.geometry import shape


HAIFA_MAPSERVER_BASE = "https://gisserver.haifa.muni.il/arcgiswebadaptor/rest/services/PublicSite/Haifa_Eng_Public/MapServer"
MIN_PLAN_INTERSECTION_RATIO = 0.0001

PLAN_LAYERS = {
    8: {"bucket": "pending_plans", "type": "deposited_plan", "name": "תוכניות מופקדות"},
    9: {"bucket": "effective_plans", "type": "statutory_plan", "name": "תוכניות מאושרות"},
    10: {"bucket": "pending_plans", "type": "plan_update", "name": "תכניות לעדכון"},
    11: {"bucket": "effective_plans", "type": "thematic_plan", "name": "תוכניות נושאיות"},
}

MAVAT_SEARCH_URL = "https://www.mavat.iplan.gov.il/SV3?searchEntity=1&searchType=3"

AUTHORITY_STATUS_SNAPSHOTS: dict[str, dict[str, Any]] = {
    "304-1266535": {
        "canonical_status": "פרסום לתוקף ברשומות",
        "lifecycle": "effective",
        "approval_or_publication_date": "2026-07-02",
        "status_updated_at": "2026-07-05",
        "status_source": {
            "name": "מינהל התכנון - מידע תכנוני",
            "url": MAVAT_SEARCH_URL,
            "confidence": 0.96,
            "retrieved_from": "authority_snapshot",
        },
        "discovery_source": {
            "name": "Tabainfo mirror of Mavat planning record",
            "url": "https://www.tabainfo.co.il/תבע/חיפה/תכנית/304-1266535/",
            "confidence": 0.78,
            "retrieved_from": "web_verification",
        },
        "plan_class": "thematic_statutory",
        "changes": ["חפ/229ה", "חפ/229י", "חפ/1400יב", "חפ/229/י/5"],
        "supersedes": [],
        "subject_to": ["חפ/229/ה/1", "תמ\"א 38", "חפ/2000"],
        "modifies": ["חפ/229ה", "חפ/229י", "חפ/1400יב", "חפ/229/י/5"],
    }
}

PLANNING_SNAPSHOTS: dict[str, list[dict[str, Any]]] = {
    "דגניה 10, חיפה": [
        {"layer": 8, "number": "304-1266535", "name": "חפ/מק/3002 - אופן מדידת גובה מבנים במגרשי מגורים בחיפה", "status": "בהפקדה", "oid": 2116, "ratio": 1.0},
        {"layer": 9, "number": "חפ/848", "name": "שנוי חלק מאיזור בתי דירות שבתכנית ת.ע. מס' 661/A לאזור מגורים ב'.", "status": "בתוקף", "oid": 893, "ratio": 1.0, "zones": [{"zone_code": "מגורים ב", "zone_name": "אזור מגורים ב'", "land_use": "מגורים", "zone_intersection_ratio": 1.0, "confidence": 0.58}]},
        {"layer": 9, "number": "חפ/848/נ\"ב", "name": "חלק מקרית-חיים מערבית, קביעת שטח הבניה המותר למגורים.", "status": "בתוקף", "oid": 900, "ratio": 1.0},
        {"layer": 9, "number": "חפ/731", "name": "SCHEME. KIRYAT HAIM WEST PARCELLATION", "status": "בתוקף", "oid": 1913, "ratio": 1.0},
        {"layer": 9, "number": "חפ/2000", "name": "חפ/2000 - תכנית מתאר כוללנית חיפה", "status": "בתוקף", "oid": 2814, "ratio": 1.0},
        {"layer": 11, "number": "229/ה", "name": "קביעת אחוזי הבניה המותרים באזורים המאושרים למגורים", "status": "בתוקף", "oid": 3, "ratio": 1.0},
    ],
    "דגניה 39, חיפה": [
        {"layer": 8, "number": "304-1266535", "name": "חפ/מק/3002 - אופן מדידת גובה מבנים במגרשי מגורים בחיפה", "status": "בהפקדה", "oid": 2116, "ratio": 1.0},
        {"layer": 9, "number": "חפ/1053", "name": "קרית חיים המרעבית - הפס הדרומי בדרך לים", "status": "בתוקף", "oid": 1186, "ratio": 1.0, "zones": [{"zone_code": None, "zone_name": "שיכון מאורגן", "land_use": "מגורים/שטחי ציבור/שטחים ירוקים", "zone_intersection_ratio": 1.0, "confidence": 0.52}]},
        {"layer": 9, "number": "חפ/2000", "name": "חפ/2000 - תכנית מתאר כוללנית חיפה", "status": "בתוקף", "oid": 2814, "ratio": 1.0},
        {"layer": 11, "number": "229/ה", "name": "קביעת אחוזי הבניה המותרים באזורים המאושרים למגורים", "status": "בתוקף", "oid": 3, "ratio": 1.0},
    ],
    "הקיבוצים 27, חיפה": [
        {"layer": 8, "number": "304-1266535", "name": "חפ/מק/3002 - אופן מדידת גובה מבנים במגרשי מגורים בחיפה", "status": "בהפקדה", "oid": 2116, "ratio": 1.0},
        {"layer": 9, "number": "חפ/1499/ב", "name": "הקמת שני בנינים נפרדים על חלקה בקרית חיים המזרחית - תיקון מס' 1.", "status": "בתוקף", "oid": 602, "ratio": 0.0006},
        {"layer": 9, "number": "חפ/62/א/2", "name": "אזור החנויות של קרית חיים.", "status": "בתוקף", "oid": 701, "ratio": 0.3588, "zones": [{"zone_code": None, "zone_name": "אזור החנויות", "land_use": "מסחר/חנויות", "zone_intersection_ratio": 0.3588, "confidence": 0.5}]},
        {"layer": 9, "number": "חפ/1853", "name": "קרוי חניות פרטיות בקרית חיים המזרחית", "status": "בתוקף", "oid": 1059, "ratio": 1.0},
        {"layer": 9, "number": "חפ/922", "name": "שכון העממי בקרית חיים, שטח הקבוצים הקטן.", "status": "בתוקף", "oid": 2646, "ratio": 1.0, "zones": [{"zone_code": "מגורים", "zone_name": "מגורים", "land_use": "מגורים", "zone_intersection_ratio": 1.0, "confidence": 0.6}]},
        {"layer": 9, "number": "חפ/2000", "name": "חפ/2000 - תכנית מתאר כוללנית חיפה", "status": "בתוקף", "oid": 2814, "ratio": 1.0},
        {"layer": 11, "number": "229/ה", "name": "קביעת אחוזי הבניה המותרים באזורים המאושרים למגורים", "status": "בתוקף", "oid": 3, "ratio": 1.0},
    ],
}


def clean(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value).replace("\xa0", " ")).strip()
    return text or None


def plan_source(layer_id: int, confidence: float, retrieved_from: str) -> dict[str, Any]:
    return {
        "name": f"Haifa municipal GIS - {PLAN_LAYERS[layer_id]['name']}",
        "url": f"{HAIFA_MAPSERVER_BASE}/{layer_id}/query",
        "confidence": confidence,
        "retrieved_from": retrieved_from,
    }


def plan_lifecycle(status: str | None) -> str:
    text = status or ""
    if text == "בתוקף" or "תוקף" in text or "אישור" in text:
        return "effective"
    if "הפקדה" in text or "הכנה" in text:
        return "pending"
    if "מבוטל" in text or "בוטל" in text:
        return "superseded"
    return "unverified"


def confidence_for_plan(ratio: float, status: str | None, retrieved_from: str) -> float:
    base = 0.55
    spatial = 0.25 if ratio >= 0.99 else 0.12 if ratio >= MIN_PLAN_INTERSECTION_RATIO else 0
    status_score = 0.08 if status in {"בתוקף", "בהפקדה"} else 0.03
    live_bonus = 0.05 if retrieved_from == "live" else 0
    return round(min(0.98, base + spatial + status_score + live_bonus), 2)


def normalize_plan_number(plan_number: str | None) -> str:
    return clean(plan_number).replace(" ", "") if plan_number else ""


def authority_status_for(plan_number: str | None) -> dict[str, Any] | None:
    return AUTHORITY_STATUS_SNAPSHOTS.get(normalize_plan_number(plan_number))


def classify_plan(layer_id: int, plan_number: str | None, plan_name: str | None, ratio: float) -> str:
    number = normalize_plan_number(plan_number)
    name = plan_name or ""
    if number in AUTHORITY_STATUS_SNAPSHOTS:
        return AUTHORITY_STATUS_SNAPSHOTS[number]["plan_class"]
    if number in {"חפ/229/ה", "חפ/229ה"} or layer_id == 11:
        return "thematic_statutory"
    if number == "חפ/2000" or "כוללנית" in name:
        return "citywide_statutory"
    if "התחדשות" in name or "פינוי" in name or "בינוי" in name:
        return "renewal_policy"
    if "תכנית אב" in name or "מדיניות" in name:
        return "master_policy"
    if ratio < 0.99:
        return "parcel_specific"
    return "local_detailed"


def governed_fields_for(plan_number: str | None, plan_class: str, plan_name: str | None) -> list[str]:
    number = normalize_plan_number(plan_number)
    name = plan_name or ""
    if number == "304-1266535":
        return ["max_height_m", "max_floors", "height_measurement_method", "special_conditions"]
    if number in {"229/ה", "חפ/229/ה", "חפ/229ה"}:
        return ["main_building_area_pct", "service_area_pct", "total_building_area_pct"]
    if number == "חפ/922":
        return ["permitted_uses", "zone_land_area_sqm", "permitted_main_floor_area_sqm", "max_units", "special_conditions"]
    if number in {"חפ/848", "חפ/1053"}:
        return ["permitted_uses", "site_coverage_pct", "front_setback_m", "side_setback_m", "rear_setback_m", "special_conditions"]
    if plan_class == "thematic_statutory" and ("אחוז" in name or "שטח" in name):
        return ["main_building_area_pct", "service_area_pct", "total_building_area_pct"]
    if plan_class == "thematic_statutory":
        return ["special_conditions"]
    if plan_class == "citywide_statutory":
        return ["permitted_uses", "special_conditions"]
    if plan_class == "parcel_specific":
        return ["permitted_uses", "building_area_sqm", "site_coverage_pct", "special_conditions"]
    return ["permitted_uses", "special_conditions"]


def applicability_for(ratio: float, lifecycle: str, plan_class: str) -> dict[str, Any]:
    applies_to_entire_parcel = ratio >= 0.99
    if applies_to_entire_parcel:
        scope = "entire_parcel"
    elif ratio >= MIN_PLAN_INTERSECTION_RATIO:
        scope = "partial_parcel"
    else:
        scope = "touching_or_negligible"
    rights_allowed = (
        applies_to_entire_parcel
        and lifecycle == "effective"
        and plan_class not in {"master_policy", "renewal_policy"}
    )
    return {
        "applies_to_entire_parcel": applies_to_entire_parcel,
        "applicability_scope": scope,
        "rights_extraction_allowed": rights_allowed,
    }


def relationship_payload(authority: dict[str, Any] | None) -> dict[str, list[str]]:
    return {
        "changes": list(authority.get("changes", [])) if authority else [],
        "supersedes": list(authority.get("supersedes", [])) if authority else [],
        "subject_to": list(authority.get("subject_to", [])) if authority else [],
        "modifies": list(authority.get("modifies", [])) if authority else [],
    }


def zoning_cells_from_attrs(attrs: dict[str, Any], source: dict[str, Any]) -> list[dict[str, Any]]:
    cells = []
    for raw in attrs.get("ZONE_CELLS", []):
        cells.append(
            {
                "zone_code": raw.get("zone_code"),
                "zone_name": raw.get("zone_name"),
                "land_use": raw.get("land_use"),
                "zone_intersection_ratio": raw.get("zone_intersection_ratio", 0.0),
                "source": source,
                "confidence": raw.get("confidence", 0.0),
            }
        )
    return cells


def polygon_ratio(parcel_polygon: dict[str, Any], plan_rings: list[list[list[float]]]) -> float:
    parcel = shape(parcel_polygon)
    plan = shape({"type": "Polygon", "coordinates": plan_rings})
    if parcel.is_empty or plan.is_empty or parcel.area == 0:
        return 0.0
    intersection = parcel.intersection(plan)
    if intersection.is_empty or intersection.area == 0:
        return 0.0
    return round(intersection.area / parcel.area, 4)


def feature_to_plan(layer_id: int, attrs: dict[str, Any], ratio: float, retrieved_from: str) -> dict[str, Any] | None:
    layer = PLAN_LAYERS[layer_id]
    number = clean(attrs.get("Taba_Num") or attrs.get("taba_num"))
    name = clean(attrs.get("taba_name") or attrs.get("Name_"))
    gis_status = clean(attrs.get("Ofi") or attrs.get("ofi"))
    if not number and not name:
        return None
    authority = authority_status_for(number)
    canonical_status = authority["canonical_status"] if authority else gis_status
    lifecycle = authority["lifecycle"] if authority else plan_lifecycle(canonical_status)
    if lifecycle == "unverified":
        canonical_status = "unverified"
    plan_class = authority["plan_class"] if authority else classify_plan(layer_id, number, name, ratio)
    applicability = applicability_for(ratio, lifecycle, plan_class)
    confidence = confidence_for_plan(ratio, canonical_status, retrieved_from)
    if authority:
        confidence = max(confidence, authority["status_source"]["confidence"])
    source = plan_source(layer_id, confidence, retrieved_from)
    status_source = authority["status_source"] if authority else source
    evidence = [
        {
            "field": "planning_context.spatial_match",
            "source_type": "official_municipal_gis",
            "source_name": source["name"],
            "source_url": source["url"],
            "confidence": confidence,
            "retrieved_from": retrieved_from,
            "spatial_evidence": True,
            "gis_status": gis_status,
        }
    ]
    status_conflicts = []
    if authority:
        evidence.append(
            {
                "field": "planning_context.canonical_status",
                "source_type": "official_planning_authority",
                "source_name": status_source["name"],
                "source_url": status_source["url"],
                "confidence": status_source["confidence"],
                "retrieved_from": status_source["retrieved_from"],
                "status_updated_at": authority["status_updated_at"],
            }
        )
        evidence.append(
            {
                "field": "planning_context.canonical_status.discovery",
                "source_type": "planning_record_mirror",
                "source_name": authority["discovery_source"]["name"],
                "source_url": authority["discovery_source"]["url"],
                "confidence": authority["discovery_source"]["confidence"],
                "retrieved_from": authority["discovery_source"]["retrieved_from"],
            }
        )
        if gis_status and gis_status != canonical_status:
            status_conflicts.append(
                {
                    "field": "status",
                    "gis_status": gis_status,
                    "canonical_status": canonical_status,
                    "winning_source": status_source,
                    "superseded_source": source,
                    "resolution": "canonical_status_uses_higher_authority_newer_planning_record",
                }
            )
    return {
        "plan_number": number,
        "plan_name": name,
        "status": canonical_status or "unverified",
        "gis_status": gis_status or "unverified",
        "canonical_status": canonical_status or "unverified",
        "status_source": status_source,
        "status_updated_at": authority["status_updated_at"] if authority else None,
        "status_conflicts": status_conflicts,
        "approval_or_publication_date": authority["approval_or_publication_date"] if authority else None,
        "plan_type": layer["type"],
        "plan_class": plan_class,
        "governs_fields": governed_fields_for(number, plan_class, name),
        "lifecycle": lifecycle,
        "source": source,
        "confidence": confidence,
        "intersection_ratio": ratio,
        "zoning_cells": zoning_cells_from_attrs(attrs, source),
        **applicability,
        **relationship_payload(authority),
        "source_updated_at": None,
        "source_layer_id": layer_id,
        "source_object_id": attrs.get("OBJECTID"),
        "evidence": evidence,
    }


def query_layer(layer_id: int, parcel_polygon: dict[str, Any], timeout: float = 10.0) -> list[dict[str, Any]] | None:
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
        response = httpx.get(f"{HAIFA_MAPSERVER_BASE}/{layer_id}/query", params=params, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None

    plans = []
    for feature in response.json().get("features", []):
        rings = feature.get("geometry", {}).get("rings", [])
        if not rings:
            continue
        ratio = polygon_ratio(parcel_polygon, rings)
        if ratio < MIN_PLAN_INTERSECTION_RATIO:
            continue
        plan = feature_to_plan(layer_id, feature.get("attributes", {}), ratio, "live")
        if plan:
            plans.append(plan)
    return plans


def snapshot_plans(normalized_address: str) -> list[dict[str, Any]]:
    plans = []
    for row in PLANNING_SNAPSHOTS.get(normalized_address, []):
        layer_id = row["layer"]
        attrs = {
            "Taba_Num": row["number"],
            "taba_name": row["name"],
            "Ofi": row["status"],
            "OBJECTID": row["oid"],
            "ZONE_CELLS": row.get("zones", []),
        }
        plan = feature_to_plan(layer_id, attrs, row["ratio"], "official_snapshot")
        if plan:
            plans.append(plan)
    return plans


def empty_context(reason: str) -> dict[str, Any]:
    return {
        "status": "unverified",
        "reason": reason,
        "effective_plans": [],
        "pending_plans": [],
        "superseded_plans": [],
        "master_plans": [],
        "all_plans": [],
    }


def build_context(plans: list[dict[str, Any]], retrieved_from: str) -> dict[str, Any]:
    context = {
        "status": "resolved",
        "retrieved_from": retrieved_from,
        "effective_plans": [],
        "pending_plans": [],
        "superseded_plans": [],
        "master_plans": [],
        "all_plans": plans,
    }
    for plan in plans:
        if plan["plan_class"] in {"master_policy", "renewal_policy"}:
            context["master_plans"].append(plan)
        elif plan["lifecycle"] == "effective":
            context["effective_plans"].append(plan)
        elif plan["lifecycle"] == "pending":
            context["pending_plans"].append(plan)
        elif plan["lifecycle"] == "superseded":
            context["superseded_plans"].append(plan)
    return context


def resolve_planning_context(address_resolution: dict[str, Any], use_live_sources: bool = True) -> dict[str, Any]:
    parcel = address_resolution["parcel_resolution"]
    if parcel["status"] != "verified" or not parcel.get("polygon"):
        return empty_context("no_verified_parcel_polygon")

    city = address_resolution["components"]["city"]
    normalized_address = address_resolution["normalized_address"]
    live_plans = []
    live_complete = use_live_sources and city == "חיפה"
    if live_complete:
        for layer_id in PLAN_LAYERS:
            plans = query_layer(layer_id, parcel["polygon"])
            if plans is None:
                live_complete = False
                break
            live_plans.extend(plans)
    if live_complete:
        return build_context(live_plans, "live")

    snapshot = snapshot_plans(normalized_address)
    if snapshot:
        return build_context(snapshot, "official_snapshot")
    return empty_context("not_found_in_checked_official_planning_layers")
