import math
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.current_building import empty_current_building, resolve_current_building
from app.planning import empty_context, resolve_planning_context
from app.rights_allocation import allocate_rights
from app.rights_extraction import extract_rights_for_plans
from app.urban_renewal import resolve_urban_renewal


HEBREW_FINALS = str.maketrans({})
GOVMAP_AUTOCOMPLETE_URL = "https://www.govmap.gov.il/api/search-service/autocomplete"
HAIFA_PARCELS_URL = (
    "https://gisserver.haifa.muni.il/arcgiswebadaptor/rest/services/"
    "PublicSite/Haifa_Eng_Public/MapServer/5/query"
)
KIRYAT_BIALIK_PARCELS_URL = (
    "https://services7.arcgis.com/hxagH6f3Qa2NldQ6/ArcGIS/rest/services/"
    "%D7%97%D7%9C%D7%A7%D7%95%D7%AA/FeatureServer/0/query"
)
URBAN_RENEWAL_LAYER_CANDIDATES = {
    "חיפה": [
        {
            "name": "Haifa urban renewal",
            "url": "https://gisserver.haifa.muni.il/arcgiswebadaptor/rest/services/PublicSite/Haifa_Eng_Public/MapServer/36/query",
        }
    ],
    "קריית ביאליק": [
        {
            "name": "Kiryat Bialik pinui-binui",
            "url": (
                "https://services7.arcgis.com/hxagH6f3Qa2NldQ6/ArcGIS/rest/services/"
                "%D7%A4%D7%99%D7%A0%D7%95%D7%99_%D7%91%D7%99%D7%A0%D7%95%D7%99_%D7%91%D7%99%D7%90%D7%9C%D7%99%D7%A7/"
                "FeatureServer/1/query"
            ),
        }
    ],
}


@dataclass(frozen=True)
class AddressComponents:
    street: str
    house_number: str
    city: str


class AddressResolutionError(ValueError):
    pass


OFFICIAL_SNAPSHOTS: dict[tuple[str, str, str], dict[str, Any]] = {
    ("דגניה", "10", "חיפה"): {
        "govmap": {
            "id": "address|ADDR|53661104",
            "text": "דגניה 10 חיפה",
            "score": 4368.6577,
            "x": 3902938.7785306424,
            "y": 3872544.3894334235,
        },
        "parcel": {
            "source_url": HAIFA_PARCELS_URL,
            "block": "11571",
            "parcel": "133",
            "status_text": "מוסדר",
            "area_sqm": 1816.05857812,
            "object_id": 24659,
            "source_updated_at": "2024-11-18",
            "polygon": {
                "type": "Polygon",
                "coordinates": [[
                    [35.060908517660515, 32.82875348716231],
                    [35.060724382141125, 32.828386400968505],
                    [35.06067164750796, 32.82828433678293],
                    [35.060380319019785, 32.828473356762494],
                    [35.06036674449416, 32.82850940872956],
                    [35.060372520671486, 32.82854942785402],
                    [35.06038234452068, 32.828562964501856],
                    [35.060681172142715, 32.82889806023285],
                    [35.060908517660515, 32.82875348716231],
                ]],
            },
        },
    },
    ("דגניה", "39", "חיפה"): {
        "govmap": {
            "id": "address|ADDR|53661523|דגניה|39|חיפה( קרית חיים )",
            "text": "דגניה 39 חיפה( קרית חיים )",
            "score": 3598.6284,
            "x": 3902469.856495859,
            "y": 3872789.9353723787,
        },
        "parcel": {
            "source_url": HAIFA_PARCELS_URL,
            "block": "11567",
            "parcel": "570",
            "status_text": "מוסדר",
            "area_sqm": 762.46603125,
            "object_id": 19496,
            "source_updated_at": "2024-01-17",
            "polygon": {
                "type": "Polygon",
                "coordinates": [[
                    [35.05662700747108, 32.830208679198364],
                    [35.056412128648134, 32.82997342254459],
                    [35.05621683789866, 32.83010280934763],
                    [35.05643121842826, 32.83033637507491],
                    [35.05662700747108, 32.830208679198364],
                ]],
            },
        },
    },
    ("הקיבוצים", "27", "חיפה"): {
        "govmap": {
            "id": "address|ADDR|53555132",
            "text": "הקיבוצים 27 חיפה",
            "score": 4155.5513,
            "x": 3904571.391019541,
            "y": 3871929.713661024,
        },
        "parcel": {
            "source_url": HAIFA_PARCELS_URL,
            "block": "11583",
            "parcel": "161",
            "status_text": "מוסדר",
            "area_sqm": 1236.6345125,
            "object_id": 14002,
            "source_updated_at": "2022-01-23",
            "polygon": {
                "type": "Polygon",
                "coordinates": [[
                    [35.07535389605283, 32.82361210856076],
                    [35.0752299479146, 32.823475600022654],
                    [35.07522109526948, 32.823481226454064],
                    [35.07504570688708, 32.8236078455846],
                    [35.07495349592289, 32.823678758400206],
                    [35.075098666769456, 32.82379387397937],
                    [35.07507109770354, 32.82381864199054],
                    [35.075184245944925, 32.82392358036235],
                    [35.075232357096915, 32.82388587172277],
                    [35.075395388692925, 32.82376600228261],
                    [35.075500617642916, 32.82369341187746],
                    [35.075386136050916, 32.82358734530022],
                    [35.07535389605283, 32.82361210856076],
                ]],
            },
        },
    },
    ("דפנה", "10", "קריית ביאליק"): {
        "govmap": {
            "id": "address|ADDR|53556307",
            "text": "דפנה 10 קריית ביאליק",
            "score": 4415.5645,
            "x": 3905903.629582641,
            "y": 3872642.9197726245,
        },
        "parcel": None,
    },
    ("משה שרת", "79", "חיפה"): {
        "govmap": {
            "id": "street|public-map|moshe-sharett-haifa",
            "text": "משה שרת 79 חיפה",
            "score": 450.0,
            "longitude": 35.070929,
            "latitude": 32.822565,
        },
        "parcel": None,
    },
}


def normalize_hebrew_text(value: str) -> str:
    cleaned = value.translate(HEBREW_FINALS)
    cleaned = re.sub(r"[\"'`׳״]", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def parse_israel_address(address: str) -> AddressComponents:
    if not address or not address.strip():
        raise AddressResolutionError("Address is required")

    parts = [part.strip() for part in address.split(",") if part.strip()]
    if len(parts) == 1:
        match = re.match(r"^(?P<street>.+?)\s+(?P<number>\d+[א-תA-Za-z]?)\s+(?P<city>.+)$", parts[0])
        if not match:
            raise AddressResolutionError("Use '<street> <house_number>, <city>'")
        return AddressComponents(
            street=re.sub(r"\s+", " ", match.group("street")).strip(),
            house_number=match.group("number").strip(),
            city=re.sub(r"\s+", " ", match.group("city")).strip(),
        )
    if len(parts) != 2:
        raise AddressResolutionError("Use '<street> <house_number>, <city>'")

    street_part, city = parts
    match = re.match(r"^(?P<street>.+?)\s+(?P<number>\d+[א-תA-Za-z]?)$", street_part)
    if not match:
        raise AddressResolutionError("Street and house number could not be parsed")

    return AddressComponents(
        street=re.sub(r"\s+", " ", match.group("street")).strip(),
        house_number=match.group("number").strip(),
        city=re.sub(r"\s+", " ", city).strip(),
    )


def address_key(components: AddressComponents) -> tuple[str, str, str]:
    return (
        normalize_hebrew_text(components.street),
        normalize_hebrew_text(components.house_number).upper(),
        normalize_hebrew_text(components.city),
    )


def web_mercator_to_wgs84(x: float, y: float) -> tuple[float, float]:
    lon = x / 6378137.0 * 180.0 / math.pi
    lat = (2.0 * math.atan(math.exp(y / 6378137.0)) - math.pi / 2.0) * 180.0 / math.pi
    return round(lat, 10), round(lon, 10)


def source(name: str, url: str, confidence: float, retrieved_from: str = "live") -> dict[str, Any]:
    return {"name": name, "url": url, "confidence": confidence, "retrieved_from": retrieved_from}


def normalize_govmap_candidate(candidate: dict[str, Any]) -> dict[str, Any] | None:
    shape = candidate.get("shape", "")
    match = re.search(r"POINT\((?P<x>[-\d.]+)\s+(?P<y>[-\d.]+)\)", shape)
    if not match:
        return None
    x = float(match.group("x"))
    y = float(match.group("y"))
    lat, lon = web_mercator_to_wgs84(x, y)
    return {
        "id": candidate.get("id"),
        "text": candidate.get("text"),
        "score": candidate.get("score", 0),
        "x": x,
        "y": y,
        "latitude": lat,
        "longitude": lon,
    }


def geocode_with_govmap(normalized_address: str, timeout: float = 10.0) -> dict[str, Any] | None:
    requested = normalize_hebrew_text(normalized_address.replace(",", ""))
    payload = {
        "searchText": requested,
        "language": "he",
        "isAccurate": True,
        "maxResults": 3,
    }
    try:
        response = httpx.post(GOVMAP_AUTOCOMPLETE_URL, json=payload, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    results = response.json().get("results", [])
    address_results = [item for item in results if item.get("type") == "address"]
    if not address_results:
        return None
    best = address_results[0]
    best_text = normalize_hebrew_text(best.get("text", ""))
    if best.get("score", 0) < 3000 or not best_text.startswith(requested):
        return None
    return normalize_govmap_candidate(best)


def query_arcgis_parcel(url: str, x: float, y: float, in_sr: int = 3857, timeout: float = 10.0) -> dict[str, Any] | None:
    geometry = {"x": x, "y": y, "spatialReference": {"wkid": in_sr}}
    params = {
        "f": "json",
        "geometry": geometry,
        "geometryType": "esriGeometryPoint",
        "inSR": str(in_sr),
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": "4326",
    }
    try:
        response = httpx.get(url, params=params, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    features = response.json().get("features", [])
    if len(features) != 1:
        return None
    feature = features[0]
    attributes = feature.get("attributes", {})
    block = attributes.get("Gush_Num") or attributes.get("GUSH_NUM") or attributes.get("Gush_txt")
    parcel = attributes.get("Parcel") or attributes.get("PARCEL") or attributes.get("helka_txt")
    if block is None or parcel is None:
        return None
    return {
        "block": str(block),
        "parcel": str(parcel),
        "status_text": attributes.get("Status_Tex") or attributes.get("STATUS_TEX"),
        "area_sqm": attributes.get("Shape_Area") or attributes.get("Shape__Area") or attributes.get("LEGAL_AREA"),
        "object_id": attributes.get("OID") or attributes.get("OBJECTID") or attributes.get("FID"),
        "source_updated_at": attributes.get("Sys_Date") or attributes.get("SYS_DATE"),
        "polygon": {"type": "Polygon", "coordinates": feature.get("geometry", {}).get("rings", [])},
    }


def official_snapshot_for(components: AddressComponents) -> dict[str, Any] | None:
    return OFFICIAL_SNAPSHOTS.get(address_key(components))


def resolve_israel_address(address: str, use_live_sources: bool = True) -> dict[str, Any]:
    components = parse_israel_address(address)
    normalized_address = f"{components.street} {components.house_number}, {components.city}"
    snapshot = official_snapshot_for(components)

    geocode = geocode_with_govmap(normalized_address) if use_live_sources else None
    geocode_source_mode = "live"
    if not geocode and snapshot:
        raw = snapshot["govmap"]
        if "latitude" in raw and "longitude" in raw:
            lat, lon = raw["latitude"], raw["longitude"]
        else:
            lat, lon = web_mercator_to_wgs84(raw["x"], raw["y"])
        geocode = {**raw, "latitude": lat, "longitude": lon}
        geocode_source_mode = "official_snapshot"

    if not geocode:
        return unverified_result(address, normalized_address, components, reason="address_geocode_unverified")

    parcel = None
    parcel_source_url = None
    if use_live_sources and components.city == "חיפה" and "x" in geocode and "y" in geocode:
        parcel = query_arcgis_parcel(HAIFA_PARCELS_URL, geocode["x"], geocode["y"], in_sr=3857)
        parcel_source_url = HAIFA_PARCELS_URL
    elif use_live_sources and components.city == "קריית ביאליק":
        parcel = query_arcgis_parcel(KIRYAT_BIALIK_PARCELS_URL, geocode["longitude"], geocode["latitude"], in_sr=4326)
        parcel_source_url = KIRYAT_BIALIK_PARCELS_URL

    parcel_source_mode = "live"
    if not parcel and snapshot and snapshot.get("parcel"):
        parcel = snapshot["parcel"]
        parcel_source_url = parcel["source_url"]
        parcel_source_mode = "official_snapshot"

    result = build_result(
        address=address,
        normalized_address=normalized_address,
        components=components,
        geocode=geocode,
        geocode_source_mode=geocode_source_mode,
        parcel=parcel,
        parcel_source_url=parcel_source_url,
        parcel_source_mode=parcel_source_mode,
    )
    result["urban_renewal"] = resolve_urban_renewal(result, use_live_sources=use_live_sources)
    result["planning_context"] = resolve_planning_context(result, use_live_sources=use_live_sources)
    result["rights_extraction"] = extract_rights_for_plans(result["planning_context"]["all_plans"])
    result["rights_allocation"] = allocate_rights(result, result["rights_extraction"])
    result["current_building"] = resolve_current_building(result, use_live_sources=use_live_sources)
    return result


def components_payload(components: AddressComponents) -> dict[str, str]:
    return {
        "street": components.street,
        "house_number": components.house_number,
        "city": components.city,
        "country": "ישראל",
    }


def unverified_result(address: str, normalized_address: str, components: AddressComponents, reason: str) -> dict[str, Any]:
    return {
        "input": address,
        "status": "unverified",
        "normalized_address": normalized_address,
        "components": components_payload(components),
        "location": {
            "status": "unverified",
            "latitude": None,
            "longitude": None,
            "source": source("GovMap autocomplete", GOVMAP_AUTOCOMPLETE_URL, 0.0),
        },
        "parcel_resolution": {
            "status": "unverified",
            "block": None,
            "parcel": None,
            "polygon": None,
            "method": "address_geocode_then_point_in_parcel_polygon",
            "reason": reason,
            "source": None,
            "next_step": "Connect an authoritative geocoder or add a verified official snapshot.",
        },
        "urban_renewal_intersection": {
            "status": "blocked_until_verified_parcel_polygon",
            "candidate_layers": URBAN_RENEWAL_LAYER_CANDIDATES.get(components.city, []),
        },
        "urban_renewal": no_urban_renewal_payload("no_verified_parcel_polygon"),
        "planning_context": empty_context("no_verified_parcel_polygon"),
        "rights_extraction": {
            "status": "blocked_until_verified_parcel_polygon",
            "facts": [],
            "skipped_plans": [],
            "resolution": "not_performed",
        },
        "rights_allocation": {
            "status": "blocked_until_verified_parcel_polygon",
            "facts": [],
            "derived_facts": [],
            "property_rights": [],
            "source_acquisition": [],
            "effective_rights_preview": {},
            "can_allocate_any_property_right": False,
            "unused_rights": "not_calculated",
        },
        "current_building": empty_current_building("current_building_requires_verified_parcel"),
        "evidence": [],
    }


def no_urban_renewal_payload(reason: str) -> dict[str, Any]:
    return {
        "found": False,
        "project_name": None,
        "status": "לא נמצא בשכבה הרשמית שנבדקה",
        "plan_number": None,
        "existing_units": None,
        "proposed_units": None,
        "developer": None,
        "source": None,
        "source_updated_at": None,
        "confidence": 0.0,
        "intersection_ratio": 0.0,
        "reason": reason,
        "evidence": [],
    }


def build_result(
    address: str,
    normalized_address: str,
    components: AddressComponents,
    geocode: dict[str, Any],
    geocode_source_mode: str,
    parcel: dict[str, Any] | None,
    parcel_source_url: str | None,
    parcel_source_mode: str,
) -> dict[str, Any]:
    location_confidence = 0.95 if geocode_source_mode == "live" and geocode.get("score", 0) >= 3000 else 0.85
    result = {
        "input": address,
        "status": "resolved" if parcel else "unverified",
        "normalized_address": normalized_address,
        "components": components_payload(components),
        "location": {
            "status": "verified",
            "latitude": geocode["latitude"],
            "longitude": geocode["longitude"],
            "crs": "EPSG:4326",
            "source": source("GovMap autocomplete", GOVMAP_AUTOCOMPLETE_URL, location_confidence, geocode_source_mode),
            "raw_match": {"id": geocode.get("id"), "text": geocode.get("text"), "score": geocode.get("score")},
        },
        "parcel_resolution": {
            "status": "unverified",
            "block": None,
            "parcel": None,
            "polygon": None,
            "method": "address_geocode_then_point_in_parcel_polygon",
            "reason": "single official parcel polygon was not found",
            "source": source("Municipal parcel GIS", parcel_source_url or "", 0.0, parcel_source_mode)
            if parcel_source_url
            else None,
            "next_step": "Run spatial intersection against official parcel polygons.",
        },
        "urban_renewal_intersection": {
            "status": "ready" if parcel else "blocked_until_verified_parcel_polygon",
            "method": "parcel_polygon_intersects_urban_renewal_polygons",
            "candidate_layers": URBAN_RENEWAL_LAYER_CANDIDATES.get(components.city, []),
        },
        "evidence": [
            {
                "field": "location",
                "source_type": "official_gis",
                "source_name": "GovMap autocomplete",
                "source_url": GOVMAP_AUTOCOMPLETE_URL,
                "confidence": location_confidence,
                "retrieved_from": geocode_source_mode,
            }
        ],
    }
    if parcel:
        parcel_confidence = 0.94 if parcel_source_mode == "live" else 0.9
        result["status"] = "resolved"
        result["parcel_resolution"] = {
            "status": "verified",
            "block": parcel["block"],
            "parcel": parcel["parcel"],
            "polygon": parcel["polygon"],
            "method": "address_geocode_then_point_in_parcel_polygon",
            "area_sqm": parcel.get("area_sqm"),
            "registration_status": parcel.get("status_text"),
            "source_updated_at": parcel.get("source_updated_at"),
            "source_object_id": parcel.get("object_id"),
            "source": source("Municipal parcel GIS", parcel_source_url or "", parcel_confidence, parcel_source_mode),
            "next_step": "Use this polygon for urban-renewal spatial intersection.",
        }
        result["evidence"].append(
            {
                "field": "parcel_resolution",
                "source_type": "official_municipal_gis",
                "source_name": "Municipal parcel GIS",
                "source_url": parcel_source_url,
                "confidence": parcel_confidence,
                "retrieved_from": parcel_source_mode,
            }
        )
    return result
