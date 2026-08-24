from app.address_resolver import resolve_israel_address


def resolve_snapshot(address: str):
    return resolve_israel_address(address, use_live_sources=False)


def allocation_for(address: str) -> dict:
    return resolve_snapshot(address)["rights_allocation"]


def facts_by_field(address: str, plan_number: str) -> dict[str, dict]:
    return {
        fact["field"]: fact
        for fact in allocation_for(address)["facts"]
        if fact["plan_number"] == plan_number
    }


def test_plan_wide_floor_area_does_not_become_property_right():
    facts = facts_by_field("הקיבוצים 27, חיפה", "חפ/922")
    floor_area = facts["permitted_main_floor_area_sqm"]

    assert floor_area["value"] == 3415
    assert floor_area["allocation_scope"] == "plan_wide_aggregate"
    assert floor_area["allocation_method"] == "not_allocated_without_historic_lot_mapping"
    assert floor_area["can_allocate_to_property"] is False
    assert floor_area["property_effect"] == "context_only"
    assert allocation_for("הקיבוצים 27, חיפה")["property_rights"] == []


def test_no_pro_rata_allocation_without_official_rule():
    allocation = allocation_for("הקיבוצים 27, חיפה")
    aggregate_facts = [
        fact for fact in allocation["facts"]
        if fact["allocation_scope"] == "plan_wide_aggregate"
    ]

    assert aggregate_facts
    assert all(fact["property_share"] is None for fact in aggregate_facts)
    assert all(fact["allocation_formula"] is None for fact in aggregate_facts)
    assert all(fact["allocation_basis"] == "plan_or_zone_aggregate_not_a_parcel_specific_right" for fact in aggregate_facts)


def test_historic_lot_mismatch_keeps_allocation_unverified_and_low_confidence():
    facts = facts_by_field("הקיבוצים 27, חיפה", "חפ/922")
    floor_area = facts["permitted_main_floor_area_sqm"]
    mapping = floor_area["historic_lot_mapping"]

    assert mapping["allocation_status"] == "unverified"
    assert mapping["current_parcel"] == "11583/161"
    assert mapping["historic_parcel_or_lot"] is None
    assert floor_area["allocation_confidence"] <= 0.3


def test_derived_twenty_percent_is_derived_not_canonical():
    allocation = allocation_for("הקיבוצים 27, חיפה")
    derived = next(fact for fact in allocation["derived_facts"] if fact["plan_number"] == "חפ/922")

    assert derived["fact_kind"] == "derived_fact"
    assert derived["field"] == "derived_ratio_candidate_pct"
    assert derived["derived_ratio_candidate"] == 19.98
    assert derived["derivation_source"] == "3415 / 17089"
    assert derived["can_allocate_to_property"] is False
    assert derived["property_effect"] == "context_only"
    assert len(derived["source_facts"]) == 2


def test_no_property_rights_without_allocation_proof():
    for address in ["דגניה 10, חיפה", "דגניה 39, חיפה", "הקיבוצים 27, חיפה"]:
        allocation = allocation_for(address)

        assert allocation["property_rights"] == []
        assert allocation["unused_rights"] == "not_calculated"


def test_haf_229h_still_does_not_emit_numeric_percentage_or_allocation():
    allocation = allocation_for("דגניה 10, חיפה")
    numeric_229h = [
        fact for fact in allocation["facts"]
        if fact["plan_number"] == "229/ה" and fact["field"].endswith("_pct")
    ]

    assert numeric_229h == []


def test_context_only_fact_never_becomes_property_right():
    facts = facts_by_field("הקיבוצים 27, חיפה", "חפ/922")
    zone_area = facts["zone_land_area_sqm"]

    assert zone_area["property_effect"] == "context_only"
    assert zone_area["can_allocate_to_property"] is True
    assert allocation_for("הקיבוצים 27, חיפה")["property_rights"] == []


def test_missing_official_haf_229h_document_returns_unresolved_not_guess():
    allocation = allocation_for("דגניה 10, חיפה")
    acquisition = next(item for item in allocation["source_acquisition"] if item["plan_number"] == "229/ה")
    preview = allocation["effective_rights_preview"]["building_percentage"]

    assert acquisition["status"] == "not_resolved"
    assert acquisition["canonical_numeric_facts_allowed"] is False
    assert preview["status"] == "unresolved"
    assert preview["value"] is None
    assert "Official rights table" in preview["missing_requirement"]


def test_effective_rights_preview_contains_only_proven_values():
    dagania = allocation_for("דגניה 10, חיפה")["effective_rights_preview"]
    hakibbutzim = allocation_for("הקיבוצים 27, חיפה")["effective_rights_preview"]

    assert dagania["land_use"]["value"] == "אזור מגורים ב'"
    assert dagania["land_use"]["status"] == "verified"
    assert dagania["building_percentage"]["value"] is None
    assert dagania["floors"]["status"] == "unresolved"
    assert dagania["setbacks"]["status"] == "unresolved"
    assert hakibbutzim["land_use"]["value"] == "מגורים"
    assert hakibbutzim["building_percentage"]["status"] == "unresolved"


def test_property_rights_require_allocation_proof_even_when_zone_governs_property():
    facts = facts_by_field("דגניה 10, חיפה", "חפ/848")
    land_use = facts["permitted_uses"]

    assert land_use["property_effect"] == "governs_property"
    assert land_use["can_allocate_to_property"] is True
    assert allocation_for("דגניה 10, חיפה")["property_rights"] == []
