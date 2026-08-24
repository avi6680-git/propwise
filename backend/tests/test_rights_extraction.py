from app.address_resolver import resolve_israel_address
from app.rights_extraction import attach_fact_metadata, mark_conflicts


def resolve_snapshot(address: str):
    return resolve_israel_address(address, use_live_sources=False)


def facts_for(address: str) -> list[dict]:
    return resolve_snapshot(address)["rights_extraction"]["facts"]


def plan_for(address: str, plan_number: str) -> dict:
    plans = resolve_snapshot(address)["planning_context"]["all_plans"]
    return next(plan for plan in plans if plan["plan_number"] == plan_number)


def test_thematic_plan_only_emits_facts_for_governed_fields():
    result = resolve_snapshot("דגניה 10, חיפה")
    thematic_plan = next(plan for plan in result["planning_context"]["all_plans"] if plan["plan_number"] == "229/ה")
    thematic_facts = [fact for fact in result["rights_extraction"]["facts"] if fact["plan_number"] == "229/ה"]

    assert thematic_plan["plan_class"] == "thematic_statutory"
    assert thematic_plan["governs_fields"] == [
        "main_building_area_pct",
        "service_area_pct",
        "total_building_area_pct",
    ]
    assert thematic_facts == []


def test_every_extracted_fact_has_document_location_and_evidence():
    for address in ["דגניה 10, חיפה", "דגניה 39, חיפה", "הקיבוצים 27, חיפה"]:
        for fact in facts_for(address):
            assert fact["source_document"]
            assert fact["source_url"]
            assert fact["page"] is not None or fact["section"]
            assert fact["table_number"] or fact["section"]
            assert fact["source_document_id"]
            assert fact["scope_type"] in {"parcel", "zone", "plan", "citywide"}
            assert fact["scope_identifier"]
            assert isinstance(fact["can_apply_to_property"], bool)
            assert isinstance(fact["requires_additional_condition"], bool)
            assert fact["extraction_method"]
            assert 0 <= fact["confidence"] <= 1
            assert fact["evidence"]
            assert fact["evidence"][0]["source_document"] == fact["source_document"]
            assert fact["evidence"][0]["source_document_id"] == fact["source_document_id"]


def test_partial_plan_does_not_generate_whole_parcel_rights():
    result = resolve_snapshot("הקיבוצים 27, חיפה")
    partial_plan = plan_for("הקיבוצים 27, חיפה", "חפ/62/א/2")
    partial_facts = [fact for fact in result["rights_extraction"]["facts"] if fact["plan_number"] == "חפ/62/א/2"]
    skipped = result["rights_extraction"]["skipped_plans"]

    assert partial_plan["rights_extraction_allowed"] is False
    assert partial_plan["applicability_scope"] == "partial_parcel"
    assert partial_facts == []
    assert any(skip["plan_number"] == "חפ/62/א/2" for skip in skipped)


def test_height_plan_does_not_emit_area_percentage_facts():
    result = resolve_snapshot("דגניה 10, חיפה")
    height_plan = plan_for("דגניה 10, חיפה", "304-1266535")
    height_facts = [fact for fact in result["rights_extraction"]["facts"] if fact["plan_number"] == "304-1266535"]

    assert height_plan["governs_fields"] == [
        "max_height_m",
        "max_floors",
        "height_measurement_method",
        "special_conditions",
    ]
    assert {fact["field"] for fact in height_facts} == {"special_conditions"}
    assert all("building_area" not in fact["field"] for fact in height_facts)


def test_haf_922_area_values_are_semantically_separated():
    facts = facts_for("הקיבוצים 27, חיפה")
    haf_922_facts = [fact for fact in facts if fact["plan_number"] == "חפ/922"]
    by_field = {fact["field"]: fact for fact in haf_922_facts}

    assert "building_area_sqm" not in by_field
    assert by_field["zone_land_area_sqm"]["value"] == 17089
    assert by_field["zone_land_area_sqm"]["scope_type"] == "zone"
    assert by_field["permitted_main_floor_area_sqm"]["value"] == 3415
    assert by_field["permitted_main_floor_area_sqm"]["column_identifier"] == "מגורים (מ\"ר)"
    assert by_field["permitted_main_floor_area_sqm"]["can_apply_to_property"] is True


def test_zoning_cell_is_attached_to_local_detailed_plan():
    plan = plan_for("דגניה 10, חיפה", "חפ/848")

    assert plan["zoning_cells"] == [
        {
            "zone_code": "מגורים ב",
            "zone_name": "אזור מגורים ב'",
            "land_use": "מגורים",
            "zone_intersection_ratio": 1.0,
            "source": plan["source"],
            "confidence": 0.58,
        }
    ]


def test_right_from_table_does_not_apply_without_matching_zone_cell():
    plan = plan_for("הקיבוצים 27, חיפה", "חפ/922")
    fact = {
        "field": "permitted_main_floor_area_sqm",
        "value": 999,
        "unit": "sqm",
        "source_document": "מסמכי תכנית חפ/922",
        "source_url": "https://www.tabanow.co.il/תבע/חיפה/חפ/922",
        "document_date": "1970-11-05",
        "page": None,
        "section": "טבלת שטחים",
        "table_number": "שטחים",
        "row_identifier": "מסחר",
        "column_identifier": "מסחר (מ\"ר)",
        "source_document_id": "haf-922-areas-table",
        "extraction_method": "manual_structuring_from_planning_record_mirror",
        "confidence": 0.6,
        "conflict": False,
        "scope_type": "zone",
        "scope_identifier": "מסחר",
        "requires_additional_condition": False,
    }

    enriched = attach_fact_metadata(fact, plan)

    assert enriched["can_apply_to_property"] is False


def test_parcel_crossing_two_zones_does_not_apply_one_zone_to_whole_parcel():
    plan = {
        "plan_number": "TEST",
        "rights_extraction_allowed": False,
        "applies_to_entire_parcel": False,
        "applicability_scope": "multi_zone_partial",
        "intersection_ratio": 1.0,
        "zoning_cells": [
            {"zone_code": "A", "zone_name": "Zone A", "land_use": "מגורים", "zone_intersection_ratio": 0.6},
            {"zone_code": "B", "zone_name": "Zone B", "land_use": "מסחר", "zone_intersection_ratio": 0.4},
        ],
    }
    fact = {
        "field": "permitted_main_floor_area_sqm",
        "value": 100,
        "unit": "sqm",
        "source_document": "doc",
        "source_url": "https://example.test",
        "document_date": None,
        "page": 3,
        "section": "זכויות",
        "table_number": "1",
        "row_identifier": "A",
        "column_identifier": "שטח",
        "source_document_id": "doc-1",
        "extraction_method": "unit_test",
        "confidence": 0.9,
        "conflict": False,
        "scope_type": "zone",
        "scope_identifier": "A",
        "requires_additional_condition": False,
    }

    enriched = attach_fact_metadata(fact, plan)

    assert enriched["applies_to_entire_parcel"] is False
    assert enriched["can_apply_to_property"] is False


def test_fact_without_precise_page_or_table_location_cannot_get_high_confidence():
    plan = plan_for("דגניה 10, חיפה", "304-1266535")
    fact = {
        "field": "special_conditions",
        "value": "general text",
        "unit": "text",
        "source_document": "doc",
        "source_url": "https://example.test",
        "document_date": None,
        "page": None,
        "section": "מטרת התכנית",
        "table_number": None,
        "row_identifier": None,
        "column_identifier": None,
        "source_document_id": "doc-general",
        "extraction_method": "unit_test",
        "confidence": 0.95,
        "conflict": False,
        "scope_type": "plan",
        "scope_identifier": "TEST",
        "requires_additional_condition": True,
    }

    enriched = attach_fact_metadata(fact, plan)

    assert enriched["confidence"] <= 0.59


def test_haf_229h_does_not_emit_numeric_building_area_percentage_without_official_table():
    facts = [fact for fact in facts_for("דגניה 10, חיפה") if fact["plan_number"] == "229/ה"]
    numeric_pct_fields = {"main_building_area_pct", "service_area_pct", "total_building_area_pct"}

    assert not any(fact["field"] in numeric_pct_fields for fact in facts)


def test_conflicts_are_marked_and_kept():
    facts = [
        {"plan_number": "TEST", "field": "max_height_m", "value": 12, "conflict": False},
        {"plan_number": "TEST", "field": "max_height_m", "value": 15, "conflict": False},
    ]

    marked = mark_conflicts(facts)

    assert len(marked) == 2
    assert all(fact["conflict"] is True for fact in marked)
