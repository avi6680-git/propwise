from copy import deepcopy
from typing import Any

from app.planning import MAVAT_SEARCH_URL, normalize_plan_number


RIGHTS_FACT_FIELDS = {
    "permitted_uses",
    "main_building_area_pct",
    "service_area_pct",
    "total_building_area_pct",
    "zone_land_area_sqm",
    "parcel_area_sqm",
    "permitted_main_floor_area_sqm",
    "permitted_service_floor_area_sqm",
    "permitted_total_floor_area_sqm",
    "existing_built_area_sqm",
    "site_coverage_pct",
    "max_floors",
    "max_height_m",
    "density_units_per_dunam",
    "max_units",
    "front_setback_m",
    "side_setback_m",
    "rear_setback_m",
    "parking_requirements",
    "special_conditions",
}

MAVAT_DOCUMENT_SOURCE = {
    "name": "מינהל התכנון / מבא\"ת - מידע תכנוני",
    "url": MAVAT_SEARCH_URL,
    "confidence": 0.78,
    "retrieved_from": "authority_document_index",
}

RIGHTS_FACT_SNAPSHOTS: dict[str, list[dict[str, Any]]] = {
    "304-1266535": [
        {
            "field": "special_conditions",
            "value": "קביעת אופן המדידה של גובה המבנה במגרשי מגורים, קביעת גובה קומות ותנאים לתוספת קומות.",
            "unit": "text",
            "source_document": "הוראות התכנית - מאושרות - חתום",
            "source_url": MAVAT_SEARCH_URL,
            "document_date": "2026-07-02",
            "page": None,
            "section": "הוראות גובה",
            "table_number": None,
            "row_identifier": None,
            "column_identifier": None,
            "source_document_id": "mavat-plan-304-1266535-approved-regulations",
            "extraction_method": "manual_structuring_from_authority_record_index",
            "confidence": 0.72,
            "conflict": False,
            "scope_type": "citywide",
            "scope_identifier": "מגרשי מגורים בחיפה",
            "requires_additional_condition": True,
        }
    ],
    "חפ/229ה": [
        {
            "field": "permitted_uses",
            "value": "אזורים מאושרים לבנייה למגורים במרחב התכנון המקומי של חיפה",
            "unit": "text",
            "source_document": "הוראות התכנית - מאושרות - חתום",
            "source_url": "https://www.tabainfo.co.il/entity/קביעת%20שטחי%20בניה%20המותרים%20במרחב%20התכנון%20של%20חיפה.-3065808",
            "document_date": "1984-02-02",
            "page": None,
            "section": "מטרות התכנית",
            "table_number": None,
            "row_identifier": None,
            "column_identifier": None,
            "source_document_id": "mavat-plan-haf-229h-approved-regulations-index",
            "extraction_method": "manual_structuring_from_mavat_mirror_until_direct_pdf_available",
            "confidence": 0.62,
            "conflict": False,
            "scope_type": "citywide",
            "scope_identifier": "אזורי מגורים במרחב התכנון חיפה",
            "requires_additional_condition": True,
        },
        {
            "field": "special_conditions",
            "value": "שטח הבניה המותר מחושב באחוזים מתוך שטח מגרש שנוצר כתוצאה מתכנית בניין עיר מאושרת, אלא אם נאמר אחרת בתקנות תכנית מאושרת.",
            "unit": "text",
            "source_document": "הוראות התכנית - סעיף 5.1",
            "source_url": "https://lawbuzz.co.il/court-decisions/1010-21-אביהו-האן-נ-ועדה-מקומית-לתוב-חיפה/",
            "document_date": None,
            "page": None,
            "section": "סעיף 5.1, מצוטט בפסק דין תכנוני",
            "table_number": None,
            "row_identifier": "5.1",
            "column_identifier": None,
            "source_document_id": "haf-229h-section-5-1-secondary-quote",
            "extraction_method": "manual_structuring_from_secondary_legal_quote",
            "confidence": 0.52,
            "conflict": False,
            "scope_type": "citywide",
            "scope_identifier": "אזורי מגורים במרחב התכנון חיפה",
            "requires_additional_condition": True,
        },
    ],
    "חפ/848": [
        {
            "field": "permitted_uses",
            "value": "אזור מגורים ב'",
            "unit": "text",
            "source_document": "תקנון/מסמכי תכנית חפ/848",
            "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/848/נב",
            "document_date": "1951-12-20",
            "page": None,
            "section": "ייעוד/מטרת התכנית",
            "table_number": None,
            "row_identifier": "אזור מגורים ב'",
            "column_identifier": "ייעוד",
            "source_document_id": "haf-848-planning-record",
            "extraction_method": "manual_structuring_from_planning_record_mirror",
            "confidence": 0.58,
            "conflict": False,
            "scope_type": "zone",
            "scope_identifier": "מגורים ב",
            "requires_additional_condition": False,
        }
    ],
    "חפ/1053": [
        {
            "field": "special_conditions",
            "value": "קביעת צורת בינוי השטח לצורכי שיכון מאורגן תוך הפרשת שטח למטרות ציבור ושטחים ירוקים פתוחים.",
            "unit": "text",
            "source_document": "תקנון תכנית חפ/1053",
            "source_url": "https://ramibox.com/taba/3001182/",
            "document_date": "1966-05-05",
            "page": None,
            "section": "מטרת התכנית",
            "table_number": None,
            "row_identifier": "שיכון מאורגן",
            "column_identifier": "הוראות בינוי",
            "source_document_id": "haf-1053-planning-record",
            "extraction_method": "manual_structuring_from_planning_record_mirror",
            "confidence": 0.58,
            "conflict": False,
            "scope_type": "zone",
            "scope_identifier": "שיכון מאורגן",
            "requires_additional_condition": True,
        }
    ],
    "חפ/922": [
        {
            "field": "permitted_uses",
            "value": "מגורים",
            "unit": "text",
            "source_document": "מסמכי תכנית חפ/922",
            "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
            "document_date": "1970-11-05",
            "page": None,
            "section": "טבלת שטחים",
            "table_number": "שטחים",
            "row_identifier": "מגורים",
            "column_identifier": "ייעוד",
            "source_document_id": "haf-922-areas-table",
            "extraction_method": "manual_structuring_from_planning_record_mirror",
            "confidence": 0.6,
            "conflict": False,
            "scope_type": "zone",
            "scope_identifier": "מגורים",
            "requires_additional_condition": False,
        },
        {
            "field": "zone_land_area_sqm",
            "value": 17089,
            "unit": "sqm",
            "source_document": "מסמכי תכנית חפ/922",
            "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
            "document_date": "1970-11-05",
            "page": None,
            "section": "טבלת שטחים",
            "table_number": "שטחים",
            "row_identifier": "מגורים",
            "column_identifier": "שטח (דונם)",
            "source_document_id": "haf-922-areas-table",
            "extraction_method": "manual_structuring_from_planning_record_mirror",
            "confidence": 0.6,
            "conflict": False,
            "scope_type": "zone",
            "scope_identifier": "מגורים",
            "requires_additional_condition": False,
        },
        {
            "field": "permitted_main_floor_area_sqm",
            "value": 3415,
            "unit": "sqm",
            "source_document": "מסמכי תכנית חפ/922",
            "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
            "document_date": "1970-11-05",
            "page": None,
            "section": "טבלת שטחים",
            "table_number": "שטחים",
            "row_identifier": "מגורים",
            "column_identifier": "מגורים (מ\"ר)",
            "source_document_id": "haf-922-areas-table",
            "extraction_method": "manual_structuring_from_planning_record_mirror",
            "confidence": 0.6,
            "conflict": False,
            "scope_type": "zone",
            "scope_identifier": "מגורים",
            "requires_additional_condition": False,
        },
        {
            "field": "special_conditions",
            "value": "הבינוי מתואר כגושי בניין בני 8 דירות כל אחד סביב שטח גנני רצוף ורחבה מרכזית.",
            "unit": "text",
            "source_document": "מסמכי תכנית חפ/922",
            "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
            "document_date": "1970-11-05",
            "page": None,
            "section": "מטרת התכנית",
            "table_number": None,
            "row_identifier": "גושי בניין בני 8 דירות",
            "column_identifier": "הוראות בינוי",
            "source_document_id": "haf-922-plan-purpose",
            "extraction_method": "manual_structuring_from_planning_record_mirror",
            "confidence": 0.58,
            "conflict": False,
            "scope_type": "zone",
            "scope_identifier": "מגורים",
            "requires_additional_condition": True,
        },
    ],
}


def normalize_rights_plan_number(plan_number: str | None) -> str:
    number = normalize_plan_number(plan_number)
    if number in {"229/ה", "חפ/229/ה"}:
        return "חפ/229ה"
    return number


def fact_allowed_for_plan(fact: dict[str, Any], plan: dict[str, Any]) -> bool:
    return fact["field"] in RIGHTS_FACT_FIELDS and fact["field"] in plan.get("governs_fields", [])


def fact_matches_zoning_cell(fact: dict[str, Any], plan: dict[str, Any]) -> bool:
    if fact.get("scope_type") != "zone":
        return True
    scope_identifier = fact.get("scope_identifier")
    return any(
        scope_identifier in {cell.get("zone_code"), cell.get("zone_name"), cell.get("land_use")}
        for cell in plan.get("zoning_cells", [])
    )


def confidence_with_source_precision(fact: dict[str, Any]) -> float:
    has_precise_location = bool(
        fact.get("page") is not None
        or (fact.get("table_number") and fact.get("row_identifier") and fact.get("column_identifier"))
        or (fact.get("section") and fact.get("row_identifier"))
    )
    confidence = float(fact["confidence"])
    if not has_precise_location:
        confidence = min(confidence, 0.59)
    if "secondary" in fact.get("extraction_method", ""):
        confidence = min(confidence, 0.55)
    return round(confidence, 2)


def attach_fact_metadata(fact: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    enriched = deepcopy(fact)
    enriched["confidence"] = confidence_with_source_precision(enriched)
    enriched["plan_number"] = plan["plan_number"]
    enriched["applies_to_entire_parcel"] = plan["applies_to_entire_parcel"]
    enriched["applicability_scope"] = plan["applicability_scope"]
    enriched["zone_code"] = None
    for cell in plan.get("zoning_cells", []):
        if enriched.get("scope_identifier") in {cell.get("zone_code"), cell.get("zone_name"), cell.get("land_use")}:
            enriched["zone_code"] = cell.get("zone_code")
            break
    enriched["can_apply_to_property"] = (
        plan["rights_extraction_allowed"]
        and (enriched.get("scope_type") != "zone" or fact_matches_zoning_cell(enriched, plan))
        and not enriched.get("requires_additional_condition", False)
    )
    enriched["evidence"] = [
        {
            "field": enriched["field"],
            "source_document": enriched["source_document"],
            "source_document_id": enriched["source_document_id"],
            "source_url": enriched["source_url"],
            "document_date": enriched["document_date"],
            "page": enriched["page"],
            "section": enriched["section"],
            "table_number": enriched["table_number"],
            "row_identifier": enriched["row_identifier"],
            "column_identifier": enriched["column_identifier"],
            "extraction_method": enriched["extraction_method"],
            "confidence": enriched["confidence"],
            "source_type": "official_planning_document"
            if enriched["source_url"] == MAVAT_SEARCH_URL
            else "planning_record_mirror",
        }
    ]
    return enriched


def mark_conflicts(facts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], set[str]] = {}
    for fact in facts:
        key = (fact["plan_number"], fact["field"])
        grouped.setdefault(key, set()).add(str(fact["value"]))
    for fact in facts:
        if len(grouped[(fact["plan_number"], fact["field"])]) > 1:
            fact["conflict"] = True
    return facts


def extract_rights_for_plan(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    if not plan.get("rights_extraction_allowed"):
        return [], {
            "plan_number": plan["plan_number"],
            "reason": "rights_extraction_not_allowed_for_applicability_scope",
            "intersection_ratio": plan["intersection_ratio"],
            "applicability_scope": plan["applicability_scope"],
        }

    facts = []
    for fact in RIGHTS_FACT_SNAPSHOTS.get(normalize_rights_plan_number(plan["plan_number"]), []):
        if fact_allowed_for_plan(fact, plan) and fact_matches_zoning_cell(fact, plan):
            facts.append(attach_fact_metadata(fact, plan))
    return facts, None


def extract_rights_for_plans(plans: list[dict[str, Any]]) -> dict[str, Any]:
    facts = []
    skipped = []
    for plan in plans:
        plan_facts, skip = extract_rights_for_plan(plan)
        facts.extend(plan_facts)
        if skip:
            skipped.append(skip)
    facts = mark_conflicts(facts)
    return {
        "status": "extracted" if facts else "no_extractable_facts",
        "facts": facts,
        "skipped_plans": skipped,
        "resolution": "not_performed",
        "notes": "Facts are extracted per plan only. No final parcel rights, hierarchy resolution, or unused-rights calculation is performed.",
    }
