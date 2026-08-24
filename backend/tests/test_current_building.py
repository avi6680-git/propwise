from pathlib import Path

from app.address_resolver import resolve_israel_address
from app import current_building

current_building.REVIEW_FACTS_PATH = Path(__file__).parent / "fixtures" / "review_facts.json"


TARGET_ADDRESSES = [
    "הקיבוצים 27, חיפה",
    "דגניה 10, חיפה",
    "דגניה 39, חיפה",
]


REQUIRED_DATUM_KEYS = {"value", "source", "permit_number", "document_date", "confidence", "evidence"}


def resolve(address: str):
    return resolve_israel_address(address, use_live_sources=False)


def assert_unresolved_datum(datum):
    assert REQUIRED_DATUM_KEYS.issubset(datum)
    assert datum["value"] is None
    assert datum["status"] == "unresolved"
    assert datum["permit_number"] is None
    assert datum["document_date"] is None
    assert datum["confidence"] == 0.0
    assert datum["evidence"]


def test_current_building_engine_returns_unresolved_without_official_permit_match():
    for address in TARGET_ADDRESSES:
        current = resolve(address)["current_building"]

        assert current["status"] == "unresolved"
        assert current["property_id"]
        assert "permits" in current
        assert "document_inventory" in current
        assert current["source_candidates"]
        assert current["current_building"]["observed_existing"]["status"] == "verified"


def test_current_building_separates_observed_registered_and_permitted_existing():
    current = resolve("דגניה 10, חיפה")["current_building"]["current_building"]

    assert set(current) == {"observed_existing", "registered_existing", "permitted_existing"}
    assert current["observed_existing"]["source_classification"] == "observed_gis"
    assert current["registered_existing"]["source_classification"] == "registered_official"
    assert current["permitted_existing"]["source_classification"] == "permitted_official"
    assert_unresolved_datum(current["registered_existing"])
    assert current["permitted_existing"]["status"] == "partially_resolved"
    assert current["permitted_existing"]["total_area_sqm"] is None


def test_approved_consumption_fields_are_unresolved_and_evidenced():
    consumption = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_rights_consumption"]

    assert consumption["status"] == "unresolved"
    for key in [
        "approved_main_area_sqm",
        "approved_service_area_sqm",
        "approved_total_area_sqm",
        "approved_units",
        "approved_floors",
        "approved_uses",
        "additions_or_changes",
    ]:
        assert_unresolved_datum(consumption[key])


def test_permit_data_does_not_leak_between_adjacent_dagania_properties():
    dagania_10 = resolve("דגניה 10, חיפה")["current_building"]
    dagania_39 = resolve("דגניה 39, חיפה")["current_building"]

    assert dagania_10["property_id"] == "11571/133"
    assert dagania_39["property_id"] == "11567/570"
    assert dagania_10["lookup_key"] != dagania_39["lookup_key"]
    assert dagania_10["building_file"]["building_file_number"] == "572035"
    assert dagania_39["building_file"]["status"] == "unresolved"
    assert dagania_10["current_building"]["observed_existing"]["buildings"][0]["building_id"] == 4256
    assert dagania_39["current_building"]["observed_existing"]["buildings"][0]["building_id"] == 7443


def test_exact_address_match_building_file_is_verified():
    current = resolve("הקיבוצים 27, חיפה")["current_building"]

    assert current["building_file"]["status"] == "verified"
    assert current["building_file"]["building_file_number"] == "664601"
    assert current["building_file"]["matched_address"] == "רח' הקיבוצים 27 חיפה"
    assert current["building_file"]["street_id"] == "169"
    assert current["applications_count"] == 4
    assert current["document_count"] > 0


def test_live_empty_building_file_lookup_falls_back_to_official_snapshot(monkeypatch):
    monkeypatch.setattr(current_building, "fetch_building_file_candidates", lambda *_args: ([], []))
    monkeypatch.setattr(current_building, "fetch_applications_and_documents", lambda *_args, **_kwargs: None)

    resolution = current_building.resolve_building_file_and_permits(
        {"street": "הקיבוצים", "house_number": "27", "city": "חיפה"},
        "11583",
        "161",
        use_live_sources=True,
    )

    assert resolution["building_file"]["status"] == "verified"
    assert resolution["building_file"]["building_file_number"] == "664601"
    assert resolution["building_file"]["source"]["retrieved_from"] == "official_snapshot"
    assert resolution["source"]["retrieved_from"] == "live_with_official_snapshot_fallback"
    assert resolution["applications_count"] == 4
    assert resolution["document_count"] > 0


def test_wrong_house_number_or_neighboring_file_is_rejected():
    current = resolve("הקיבוצים 27, חיפה")["current_building"]
    rejected = next(candidate for candidate in current["building_file_candidates"] if candidate["building_file_number"] == "20096000")

    assert rejected["matched_address"] == "רח' לוטוס 25 חיפה"
    assert rejected["parcel_match"] is True
    assert rejected["exact_address_match"] is False
    assert rejected["exact_match"] is False


def test_multiple_or_conflicting_building_files_are_preserved_not_selected():
    current = resolve("דגניה 39, חיפה")["current_building"]

    assert current["building_file"]["status"] == "unresolved"
    assert current["building_file"]["building_file_number"] is None
    assert current["building_file"]["candidates"]
    assert any(candidate["parcel_match"] for candidate in current["building_file"]["candidates"])
    assert any(not candidate["exact_address_match"] for candidate in current["building_file"]["candidates"])


def test_missing_file_returns_unresolved_for_wrong_address():
    current = resolve("משה שרת 79, חיפה")["current_building"]

    assert current["status"] == "blocked"
    assert current["building_file"]["status"] == "unresolved"


def test_permit_inventory_does_not_resolve_permitted_existing_or_approved_area():
    current = resolve("הקיבוצים 27, חיפה")["current_building"]

    assert current["permits_found"] is True
    assert current["current_building"]["permitted_existing"]["status"] == "partially_resolved"
    assert current["current_building"]["permitted_existing"]["total_area_sqm"] is None
    assert current["approved_rights_consumption"]["approved_total_area_sqm"]["status"] == "unresolved"
    assert current["approved_rights_consumption"]["approved_total_area_sqm"]["value"] is None


def test_document_inventory_has_source_and_hash_field():
    current = resolve("הקיבוצים 27, חיפה")["current_building"]
    doc = current["document_inventory"][0]

    assert doc["document_id"].startswith("{")
    assert doc["official_url"].startswith("https://handasi.complot.co.il/")
    assert doc["source"]["classification"] == "permitted_official"
    assert "sha256" in doc
    assert doc["sha256_status"] in {"available", "not_downloaded_inventory_only"}


def test_non_permit_area_sources_are_not_treated_as_approved_area():
    registered = resolve("דגניה 39, חיפה")["current_building"]["current_building"]["registered_existing"]
    reason = registered["evidence"][0]["reason"]

    assert registered["status"] == "unresolved"
    assert "arnona" in reason
    assert "not used as permit evidence" in reason


def test_current_building_is_blocked_without_verified_parcel():
    current = resolve("דפנה 10, קריית ביאליק")["current_building"]

    assert current["status"] == "blocked"
    assert current["property_id"] is None
    assert current["permits"] == []


def test_adjacent_building_is_not_assigned_to_property():
    observed = resolve("דגניה 10, חיפה")["current_building"]["current_building"]["observed_existing"]

    assert observed["building_count"] == 1
    assert [building["building_id"] for building in observed["buildings"]] == [4256]
    excluded_ids = {building["building_id"] for building in observed["excluded_candidates"]}
    assert 4255 in excluded_ids
    assert all(
        building["building_intersection_ratio"] < 0.5
        for building in observed["excluded_candidates"]
    )


def test_multiple_building_candidates_are_kept_separately():
    observed = resolve("הקיבוצים 27, חיפה")["current_building"]["current_building"]["observed_existing"]

    assert observed["building_count"] == 1
    assert observed["buildings"][0]["building_id"] == 5120
    assert observed["excluded_candidates"][0]["building_id"] == 5117
    assert observed["buildings"][0]["building_geometry"]["type"] == "Polygon"


def test_footprint_does_not_become_permitted_floor_area():
    current = resolve("הקיבוצים 27, חיפה")["current_building"]
    observed = current["current_building"]["observed_existing"]
    permitted = current["approved_rights_consumption"]["approved_total_area_sqm"]

    assert observed["primary_building_footprint_sqm"] == 321.82
    assert permitted["status"] == "unresolved"
    assert permitted["value"] is None
    assert "footprint_area_sqm_is_not_permitted_floor_area" in observed["safeguards"]


def test_no_floors_or_height_inference_from_observed_geometry():
    current = resolve("דגניה 39, חיפה")["current_building"]
    observed_building = current["current_building"]["observed_existing"]["buildings"][0]
    approved_floors = current["approved_rights_consumption"]["approved_floors"]

    assert approved_floors["status"] == "unresolved"
    assert approved_floors["value"] is None
    assert "Elevation" in observed_building["raw_attributes"]
    assert "max_height_m" not in observed_building
    assert "floors" not in observed_building
    assert "elevation_is_not_interpreted_as_building_height" in current["current_building"]["observed_existing"]["safeguards"]


def test_approved_permit_extraction_runs_only_for_verified_target_files():
    hakibbutzim = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    dagania_10 = resolve("דגניה 10, חיפה")["current_building"]["approved_permit_extraction"]
    dagania_39 = resolve("דגניה 39, חיפה")["current_building"]["approved_permit_extraction"]

    assert hakibbutzim["building_file_number"] == "664601"
    assert dagania_10["building_file_number"] == "572035"
    assert hakibbutzim["status"] == "partially_resolved"
    assert dagania_10["status"] == "partially_resolved"
    assert dagania_39["status"] == "not_run"


def test_unresolved_scan_is_not_guessed_and_fact_requires_evidence():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]

    assert extraction["approved_facts"]
    for fact in extraction["approved_facts"]:
        assert fact["source_document_id"]
        assert fact["source_url"].startswith("https://handasi.complot.co.il/")
        assert fact["page_sheet"]
        assert fact["exact_label_table"]
    assert extraction["extraction_attempts"]
    for attempt in extraction["extraction_attempts"]:
        assert attempt["status"] == "needs_review"
        assert attempt["value"] is None
        assert attempt["page_sheet"] is None
        assert attempt["exact_label_table"] is None
        assert attempt["evidence"]


def test_current_building_can_load_verified_facts_from_postgres(monkeypatch):
    monkeypatch.setenv("REVIEW_STORE_BACKEND", "postgres")
    monkeypatch.setattr(
        current_building,
        "load_verified_review_facts_from_postgres",
        lambda building_file_number: [
            {
                "fact_id": "pg-fact",
                "document_id": "{DOC}",
                "field": "permit_status",
                "permit_number": f"{building_file_number}00",
                "verified_value": "approved",
                "verification_level": "human_verified",
                "deleted": False,
                "source_document_id": "{DOC}",
                "source_url": "https://example.test",
                "page_sheet": "1",
                "exact_label_table": "permit header",
            }
        ],
    )

    facts = current_building.load_verified_review_facts("664601")

    assert facts[0]["fact_id"] == "pg-fact"
    assert facts[0]["permit_number"] == "66460100"


def test_amendments_are_not_counted_twice_or_aggregated():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]

    assert extraction["aggregation_policy"] == "do_not_sum_permits_until_permit_effect_relationships_are_verified"
    assert extraction["permitted_existing_snapshot"]["total_area_sqm"] is None
    assert all("permit_effect" in item for item in extraction["permit_chronology"])
    addition = next(item for item in extraction["permit_chronology"] if item["permit_application_number"] == "66460101")
    assert addition["permit_effect"] == "adds_area"


def test_service_area_does_not_mix_with_main_area():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    attempts = {attempt["field"]: attempt for attempt in extraction["extraction_attempts"]}

    assert attempts["approved_main_area_sqm"]["field"] != attempts["approved_service_area_sqm"]["field"]
    assert attempts["approved_main_area_sqm"]["value"] is None
    assert attempts["approved_service_area_sqm"]["value"] is None


def test_drawing_without_extracted_official_fact_is_not_permitted_existing():
    current = resolve("דגניה 10, חיפה")["current_building"]

    assert any(document["type"] in {"permit", "approved_plan_or_drawing"} for document in current["document_inventory"])
    assert current["current_building"]["permitted_existing"]["main_area_sqm"] is None
    assert current["current_building"]["permitted_existing"]["confidence"] == 0.0


def test_verified_partial_area_does_not_become_whole_property_snapshot():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    snapshot = extraction["permitted_existing_snapshot"]
    partial_area = next(fact for fact in extraction["approved_facts"] if fact["field"] == "approved_main_area_sqm")

    assert partial_area["value"] == "20.19"
    assert partial_area["can_apply_to_property"] is False
    assert partial_area["applicability_scope"] == "permit_delta_for_apartment"
    assert snapshot["status"] == "partially_resolved"
    assert snapshot["latest_verified_permit"] == "66460101"
    assert snapshot["current_governing_permit"] == "unresolved"
    assert snapshot["as_of_date"] == "15/09/1989"
    assert snapshot["main_area_sqm"] is None
    assert snapshot["total_area_sqm"] is None


def test_later_unresolved_permit_prevents_final_governing_permit():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    snapshot = extraction["permitted_existing_snapshot"]
    later = next(item for item in extraction["permit_chronology"] if item["permit_application_number"] == "66460103")

    assert later["status"] == "unresolved_no_documents"
    assert snapshot["latest_verified_permit"] == "66460101"
    assert snapshot["current_governing_permit"] == "unresolved"
    assert any("66460103" in item for item in snapshot["missing_requirements"])


def test_neighbor_later_application_does_not_alter_permitted_snapshot():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    app02 = next(item for item in extraction["permit_chronology"] if item["permit_application_number"] == "66460102")
    snapshot = extraction["permitted_existing_snapshot"]

    assert app02["status"] == "approved"
    assert app02["scope"] == "neighbor_property"
    assert app02["permit_effect"] == "rejected_for_property"
    assert snapshot["main_area_sqm"] is None
    assert snapshot["total_area_sqm"] is None


def test_snapshot_numbers_require_navigable_document_source():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    snapshot = extraction["permitted_existing_snapshot"]

    for field in ["main_area_sqm", "service_area_sqm", "total_area_sqm", "units", "floors"]:
        if snapshot[field] is None:
            continue
        evidence = [item for item in snapshot["evidence"] if item["field"].replace("approved_", "").replace("_sqm", "_sqm") in field]
        assert evidence
        assert all(item["source_url"] and item["page_sheet"] and item["exact_label_table"] for item in evidence)


def test_observed_vs_permitted_is_only_a_consistency_preview():
    extraction = resolve("הקיבוצים 27, חיפה")["current_building"]["approved_permit_extraction"]
    consistency = extraction["observed_vs_permitted_consistency"]

    assert consistency["status"] == "not_comparable"
    assert consistency["observed_footprint_sqm"] == 321.82
    assert consistency["approved_footprint_sqm"] is None


def test_dagania_39_identity_resolution_preserves_conflict():
    current = resolve("דגניה 39, חיפה")["current_building"]
    identity = current["building_identity_resolution"]

    assert current["building_file"]["status"] == "unresolved"
    assert identity["status"] == "unresolved"
    assert identity["decision"] == "do_not_promote_canonical_building_file"
    assert any(candidate["historic_parcel"] == "11567/561" for candidate in identity["candidates"])
    assert any(candidate["historic_parcel"] == "11567/570" for candidate in identity["candidates"])
