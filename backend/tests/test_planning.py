from app.address_resolver import resolve_israel_address


def resolve_snapshot(address: str):
    return resolve_israel_address(address, use_live_sources=False)


def plan_numbers(plans: list[dict]) -> set[str]:
    return {plan["plan_number"] for plan in plans}


def assert_official_plan_payload(plan: dict):
    assert plan["plan_number"] or plan["plan_name"]
    assert plan["status"]
    assert plan["gis_status"]
    assert plan["canonical_status"]
    assert plan["status_source"]["url"]
    assert plan["plan_type"]
    assert plan["plan_class"] in {
        "parcel_specific",
        "local_detailed",
        "thematic_statutory",
        "citywide_statutory",
        "master_policy",
        "renewal_policy",
    }
    assert plan["lifecycle"] in {"effective", "pending", "superseded", "unverified"}
    assert plan["source"]["url"]
    assert plan["source"]["name"]
    assert 0 <= plan["confidence"] <= 1
    assert plan["intersection_ratio"] > 0
    assert plan["applicability_scope"] in {"entire_parcel", "partial_parcel", "touching_or_negligible"}
    assert isinstance(plan["applies_to_entire_parcel"], bool)
    assert isinstance(plan["rights_extraction_allowed"], bool)
    assert plan["evidence"]
    assert plan["approval_or_publication_date"] is None or isinstance(plan["approval_or_publication_date"], str)


def test_planning_context_is_built_only_from_verified_parcel_polygon():
    resolved = resolve_snapshot("דגניה 10, חיפה")
    unverified = resolve_snapshot("דפנה 10, קריית ביאליק")

    assert resolved["parcel_resolution"]["status"] == "verified"
    assert resolved["planning_context"]["status"] == "resolved"
    assert resolved["planning_context"]["all_plans"]
    assert unverified["parcel_resolution"]["status"] == "unverified"
    assert unverified["planning_context"]["status"] == "unverified"
    assert unverified["planning_context"]["all_plans"] == []


def test_every_planning_match_has_official_source_and_spatial_evidence():
    for address in ["דגניה 10, חיפה", "דגניה 39, חיפה", "הקיבוצים 27, חיפה"]:
        context = resolve_snapshot(address)["planning_context"]

        for plan in context["all_plans"]:
            assert_official_plan_payload(plan)
            assert plan["source"]["retrieved_from"] == "official_snapshot"
            assert plan["evidence"][0]["source_type"] == "official_municipal_gis"
            assert plan["evidence"][0]["spatial_evidence"] is True


def test_authoritative_status_overrides_stale_gis_status_and_keeps_conflict_evidence():
    context = resolve_snapshot("דגניה 10, חיפה")["planning_context"]
    plan = next(plan for plan in context["all_plans"] if plan["plan_number"] == "304-1266535")

    assert plan["gis_status"] == "בהפקדה"
    assert plan["canonical_status"] == "פרסום לתוקף ברשומות"
    assert plan["lifecycle"] == "effective"
    assert plan["approval_or_publication_date"] == "2026-07-02"
    assert plan["status_updated_at"] == "2026-07-05"
    assert plan["status_source"]["name"] == "מינהל התכנון - מידע תכנוני"
    assert plan["status_conflicts"]
    assert plan["status_conflicts"][0]["gis_status"] == "בהפקדה"
    assert "304-1266535" in plan_numbers(context["effective_plans"])
    assert "304-1266535" not in plan_numbers(context["pending_plans"])


def test_thematic_statutory_plan_is_not_classified_as_master_policy():
    context = resolve_snapshot("דגניה 10, חיפה")["planning_context"]
    plan = next(plan for plan in context["all_plans"] if plan["plan_number"] == "229/ה")

    assert plan["plan_class"] == "thematic_statutory"
    assert plan["lifecycle"] == "effective"
    assert plan not in context["master_plans"]
    assert plan in context["effective_plans"]


def test_dagania_parcels_do_not_mix_plans():
    dagania_10 = resolve_snapshot("דגניה 10, חיפה")["planning_context"]
    dagania_39 = resolve_snapshot("דגניה 39, חיפה")["planning_context"]

    dagania_10_effective = plan_numbers(dagania_10["effective_plans"])
    dagania_39_effective = plan_numbers(dagania_39["effective_plans"])

    assert "חפ/848" in dagania_10_effective
    assert "חפ/848/נ\"ב" in dagania_10_effective
    assert "חפ/848" not in dagania_39_effective
    assert "חפ/848/נ\"ב" not in dagania_39_effective
    assert "חפ/1053" in dagania_39_effective


def test_hakibbutzim_parcel_keeps_its_own_plans():
    hakibbutzim = resolve_snapshot("הקיבוצים 27, חיפה")["planning_context"]
    effective = plan_numbers(hakibbutzim["effective_plans"])

    assert "חפ/922" in effective
    assert "חפ/62/א/2" in effective
    assert "חפ/848" not in effective
    assert "חפ/1053" not in effective


def test_partial_intersection_blocks_whole_parcel_rights_extraction():
    context = resolve_snapshot("הקיבוצים 27, חיפה")["planning_context"]
    plan = next(plan for plan in context["all_plans"] if plan["plan_number"] == "חפ/62/א/2")

    assert plan["intersection_ratio"] == 0.3588
    assert plan["applies_to_entire_parcel"] is False
    assert plan["applicability_scope"] == "partial_parcel"
    assert plan["rights_extraction_allowed"] is False


def test_planning_context_does_not_infer_building_rights():
    context = resolve_snapshot("דגניה 10, חיפה")["planning_context"]
    forbidden_fields = {"floors", "units", "coverage", "building_rights", "unused_rights"}

    for plan in context["all_plans"]:
        assert forbidden_fields.isdisjoint(plan.keys())
