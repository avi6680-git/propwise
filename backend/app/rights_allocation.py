from copy import deepcopy
from typing import Any

from app.canonical_documents import haifa_229_harvest


HISTORIC_LOT_MAPPINGS: dict[tuple[str, str, str], dict[str, Any]] = {
    ("הקיבוצים 27, חיפה", "חפ/922", "11583/161"): {
        "allocation_status": "unverified",
        "current_parcel": "11583/161",
        "historic_parcel_or_lot": None,
        "plan_zone_or_lot": None,
        "source": {
            "name": "חפ/922 planning record - lots table",
            "url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
            "confidence": 0.6,
            "retrieved_from": "planning_record_mirror",
        },
        "evidence": [
            {
                "field": "historic_lot_mapping",
                "source_document": "מסמכי תכנית חפ/922",
                "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
                "section": "מגרשים I-XIII וגושים/חלקות",
                "finding": "Current parcel 11583/161 is included in the plan parcel list, but no exact mapping to lot I-XIII was found.",
                "confidence": 0.45,
            }
        ],
    }
}

SOURCE_ACQUISITION_STATUS: dict[str, dict[str, Any]] = {
    "חפ/229ה": {
        "status": "not_resolved",
        "official_source_attempted": "מינהל התכנון / מבא\"ת",
        "found_non_canonical_indexes": [
            "https://www.tabainfo.co.il/entity/קביעת%20שטחי%20בניה%20המותרים%20במרחב%20התכנון%20של%20חיפה.-3065808",
            "https://www.tabanow.co.il/תבע/חיפה/חפ/229ה",
        ],
        "missing_requirements": [
            "Direct official Mavat document URL for approved regulations",
            "Official rights table page number",
            "Official row for the matched residential zone/lot type",
            "Official conditions for lot size, residential zone, floors, and exceptions",
        ],
        "canonical_numeric_facts_allowed": False,
    },
    "חפ/922": {
        "status": "partially_resolved",
        "official_source_attempted": "מינהל התכנון / מבא\"ת",
        "found_non_canonical_indexes": [
            "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
        ],
        "missing_requirements": [
            "Official plan map / תשריט linking current parcel 11583/161 to lot I-XIII",
            "Official allocation table if rights must be assigned by historic lot",
        ],
        "canonical_numeric_facts_allowed": False,
    },
}


def parcel_identifier(address_resolution: dict[str, Any]) -> str | None:
    parcel = address_resolution.get("parcel_resolution", {})
    block = parcel.get("block")
    parcel_number = parcel.get("parcel")
    if not block or not parcel_number:
        return None
    return f"{block}/{parcel_number}"


def mapping_for(address_resolution: dict[str, Any], plan_number: str) -> dict[str, Any]:
    normalized_address = address_resolution["normalized_address"]
    parcel_id = parcel_identifier(address_resolution)
    mapping = HISTORIC_LOT_MAPPINGS.get((normalized_address, plan_number, parcel_id or ""))
    if mapping:
        return deepcopy(mapping)
    return {
        "allocation_status": "unverified",
        "current_parcel": parcel_id,
        "historic_parcel_or_lot": None,
        "plan_zone_or_lot": None,
        "source": None,
        "evidence": [],
    }


def allocation_scope_for(fact: dict[str, Any]) -> str:
    if fact["field"] in {
        "permitted_main_floor_area_sqm",
        "permitted_service_floor_area_sqm",
        "permitted_total_floor_area_sqm",
        "max_units",
    }:
        return "plan_wide_aggregate"
    if fact["field"].endswith("_pct"):
        return "percentage_based"
    if fact["field"] in {"max_height_m", "max_floors", "special_conditions"} and fact.get("requires_additional_condition"):
        return "formula_based"
    if fact.get("scope_type") == "zone":
        return "zone_wide"
    if fact.get("scope_type") == "parcel":
        return "parcel_specific"
    return "plan_wide_aggregate"


def allocation_for_fact(fact: dict[str, Any], address_resolution: dict[str, Any]) -> dict[str, Any]:
    enriched = deepcopy(fact)
    mapping = mapping_for(address_resolution, enriched["plan_number"])
    scope = allocation_scope_for(enriched)
    property_share = None
    allocation_formula = None
    can_allocate = False
    allocation_method = "not_allocated"
    allocation_basis = "no_verified_allocation_rule"
    confidence = 0.0

    if scope == "zone_wide" and enriched.get("can_apply_to_property"):
        allocation_method = "direct_zone_match"
        allocation_basis = "parcel_intersects_verified_zone_cell"
        can_allocate = True
        confidence = min(0.7, enriched["confidence"])
    elif scope == "formula_based":
        allocation_method = "not_allocated_condition_required"
        allocation_basis = "formula_or_condition_required_before_property_application"
        confidence = min(0.45, enriched["confidence"])
    elif scope == "plan_wide_aggregate":
        allocation_method = "not_allocated_without_historic_lot_mapping"
        allocation_basis = "plan_or_zone_aggregate_not_a_parcel_specific_right"
        confidence = min(0.35, enriched["confidence"])
    elif scope == "percentage_based":
        allocation_method = "not_allocated_without_official_percentage_row"
        allocation_basis = "percentage_requires_official_rights_table_row_match"
        confidence = min(0.4, enriched["confidence"])

    if mapping["allocation_status"] == "unverified" and scope in {"historic_lot_specific", "plan_wide_aggregate"}:
        confidence = min(confidence, 0.3)

    property_effect = "context_only"
    if can_allocate and scope == "zone_wide" and enriched["field"] == "permitted_uses":
        property_effect = "governs_property"
    elif can_allocate and scope in {"parcel_specific", "historic_lot_specific", "percentage_based"}:
        property_effect = "allocatable_right"

    enriched.update(
        {
            "fact_kind": "canonical_fact",
            "property_effect": property_effect,
            "allocation_scope": scope,
            "allocation_method": allocation_method,
            "allocation_formula": allocation_formula,
            "allocation_basis": allocation_basis,
            "property_share": property_share,
            "can_allocate_to_property": can_allocate,
            "allocation_confidence": round(confidence, 2),
            "historic_lot_mapping": mapping,
        }
    )
    return enriched


def derived_ratio_candidates(allocated_facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    derived = []
    facts_by_plan: dict[str, dict[str, dict[str, Any]]] = {}
    for fact in allocated_facts:
        facts_by_plan.setdefault(fact["plan_number"], {})[fact["field"]] = fact

    for plan_number, facts in facts_by_plan.items():
        floor_area = facts.get("permitted_main_floor_area_sqm")
        land_area = facts.get("zone_land_area_sqm")
        if not floor_area or not land_area or not land_area["value"]:
            continue
        ratio = round((float(floor_area["value"]) / float(land_area["value"])) * 100, 2)
        derived.append(
            {
                "fact_kind": "derived_fact",
                "plan_number": plan_number,
                "field": "derived_ratio_candidate_pct",
                "value": ratio,
                "unit": "pct",
                "derived_ratio_candidate": ratio,
                "derivation_source": f"{floor_area['value']} / {land_area['value']}",
                "source_facts": [floor_area, land_area],
                "allocation_scope": "percentage_based",
                "allocation_method": "not_allocated_derived_from_aggregate_values",
                "allocation_formula": "permitted_main_floor_area_sqm / zone_land_area_sqm * 100",
                "allocation_basis": "derived_math_candidate_only_no_official_parcel_allocation_rule",
                "property_share": None,
                "can_allocate_to_property": False,
                "allocation_confidence": 0.25,
                "property_effect": "context_only",
                "conflict": False,
                "evidence": [
                    {
                        "field": "derived_ratio_candidate_pct",
                        "source_facts": [
                            {
                                "plan_number": floor_area["plan_number"],
                                "field": floor_area["field"],
                                "value": floor_area["value"],
                                "source_document_id": floor_area["source_document_id"],
                            },
                            {
                                "plan_number": land_area["plan_number"],
                                "field": land_area["field"],
                                "value": land_area["value"],
                                "source_document_id": land_area["source_document_id"],
                            },
                        ],
                        "confidence": 0.25,
                    }
                ],
            }
        )
    return derived


def source_status_for_plan(plan_number: str) -> dict[str, Any] | None:
    normalized = plan_number.replace(" ", "")
    if normalized in {"229/ה", "חפ/229/ה"}:
        normalized = "חפ/229ה"
    return SOURCE_ACQUISITION_STATUS.get(normalized)


def source_acquisition_summary(plans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    summaries = []
    for plan in plans:
        status = source_status_for_plan(plan["plan_number"])
        if not status:
            continue
        key = plan["plan_number"]
        if key in seen:
            continue
        seen.add(key)
        summaries.append({"plan_number": key, **status})
    return summaries


def effective_rights_preview(allocated_facts: list[dict[str, Any]], source_summary: list[dict[str, Any]]) -> dict[str, Any]:
    land_use_fact = next(
        (
            fact for fact in allocated_facts
            if fact["field"] == "permitted_uses" and fact["property_effect"] == "governs_property"
        ),
        None,
    )
    height_fact = next(
        (fact for fact in allocated_facts if fact["plan_number"] == "304-1266535" and fact["field"] == "special_conditions"),
        None,
    )
    source_by_plan = {item["plan_number"]: item for item in source_summary}
    h229 = source_by_plan.get("229/ה") or source_by_plan.get("חפ/229ה")
    building_pct_missing = "official חפ/229/ה rights table with exact row/column for the matched zone"
    if h229:
        building_pct_missing = "; ".join(h229["missing_requirements"])
    return {
        "land_use": {
            "value": land_use_fact["value"] if land_use_fact else None,
            "status": "verified" if land_use_fact else "unresolved",
            "governing_plan": land_use_fact["plan_number"] if land_use_fact else None,
            "exact_source": land_use_fact["source_document_id"] if land_use_fact else None,
            "confidence": land_use_fact["allocation_confidence"] if land_use_fact else 0.0,
            "missing_requirement": None if land_use_fact else "verified zone match and land-use fact",
        },
        "building_percentage": {
            "value": None,
            "status": "unresolved",
            "governing_plan": "229/ה",
            "exact_source": None,
            "confidence": 0.0,
            "missing_requirement": building_pct_missing,
        },
        "floors": {
            "value": None,
            "status": "unresolved",
            "governing_plan": None,
            "exact_source": None,
            "confidence": 0.0,
            "missing_requirement": "official rights table or detailed plan provision for max floors",
        },
        "height": {
            "value": None,
            "status": "conditional/unresolved" if height_fact else "unresolved",
            "governing_plan": "304-1266535" if height_fact else None,
            "exact_source": height_fact["source_document_id"] if height_fact else None,
            "confidence": height_fact["allocation_confidence"] if height_fact else 0.0,
            "missing_requirement": "specific height rule, matched zone/lot conditions, and numeric max height/floors",
        },
        "setbacks": {
            "value": None,
            "status": "unresolved",
            "governing_plan": None,
            "exact_source": None,
            "confidence": 0.0,
            "missing_requirement": "official table/section with front/side/rear setback row for matched lot/zone",
        },
    }


def allocate_rights(address_resolution: dict[str, Any], rights_extraction: dict[str, Any]) -> dict[str, Any]:
    allocated_facts = [
        allocation_for_fact(fact, address_resolution)
        for fact in rights_extraction.get("facts", [])
    ]
    derived_facts = derived_ratio_candidates(allocated_facts)
    source_summary = source_acquisition_summary(address_resolution.get("planning_context", {}).get("all_plans", []))
    can_allocate_any_property_right = any(
        fact["can_allocate_to_property"]
        and fact["allocation_scope"] in {"parcel_specific", "historic_lot_specific", "percentage_based"}
        for fact in allocated_facts
    )
    return {
        "status": "allocated" if allocated_facts or derived_facts else "no_allocatable_facts",
        "facts": allocated_facts,
        "derived_facts": derived_facts,
        "property_rights": [],
        "source_acquisition": source_summary,
        "canonical_document_harvest": haifa_229_harvest(),
        "effective_rights_preview": effective_rights_preview(allocated_facts, source_summary),
        "can_allocate_any_property_right": can_allocate_any_property_right,
        "unused_rights": "not_calculated",
        "notes": "No final property rights are calculated. Plan-wide aggregates and derived ratios are not allocated without an official allocation rule and verified historic lot mapping.",
    }
