from app.canonical_documents import haifa_229_harvest


def harvest():
    return haifa_229_harvest(fetched_at="2026-08-23T00:00:00+00:00")


def test_commercial_source_never_becomes_canonical():
    result = harvest()
    all_documents = result["documents"] + result["supporting_documents"]

    for document in all_documents:
        if document["is_canonical"]:
            assert document["official_url"].startswith("https://apps.land.gov.il/") or document["official_url"].startswith(
                "https://www.mavat.iplan.gov.il/"
            )
        for discovery in document.get("discovery_sources", []):
            assert discovery != document.get("official_url")


def test_downloaded_official_documents_have_hash_page_count_and_cache_path():
    result = harvest()
    found_documents = [
        document for document in result["documents"] + result["supporting_documents"]
        if document["acquisition_status"] == "found"
    ]

    assert found_documents
    for document in found_documents:
        assert document["sha256"]
        assert len(document["sha256"]) == 64
        assert document["page_count"] is not None
        assert document["page_count"] > 0
        assert document["local_path"]
        assert document["fetched_at"] == "2026-08-23T00:00:00+00:00"


def test_relation_graph_keeps_original_and_modifying_plans():
    result = harvest()
    plan_numbers = {document["plan_number"] for document in result["documents"]}
    relations = result["relations"]

    assert "חפ/229/ה" in plan_numbers
    assert "חפ/229/ה/1" in plan_numbers
    assert {"from_plan": "חפ/229/ה/1", "relation": "changes", "to_plan": "חפ/229/ה"} in relations


def test_extracted_numeric_right_requires_exact_section_and_is_not_guessed():
    result = harvest()

    for right in result["numeric_rights"]:
        assert right["numeric_rights_extracted"] is False
        assert right["exact_section"] is None
        assert right["confidence"] == 0.0


def test_failure_to_download_returns_blocked_not_guessed():
    result = harvest()
    haf_229h = next(document for document in result["documents"] if document["plan_number"] == "חפ/229/ה")
    numeric_status = next(right for right in result["numeric_rights"] if right["plan_number"] == "חפ/229/ה")

    assert haf_229h["acquisition_status"] == "blocked"
    assert haf_229h["is_canonical"] is False
    assert haf_229h["sha256"] is None
    assert "direct official PDF URL" in haf_229h["missing_requirement"]
    assert "manual retrieval" in haf_229h["missing_requirement"]
    assert numeric_status["status"] == "blocked"
    assert numeric_status["numeric_rights_extracted"] is False


def test_residential_a_percentage_does_not_leak_to_residential_b():
    result = harvest()
    candidate = next(
        item for item in result["rights_matrix_candidates"]
        if item["field"] == "main_building_area_pct" and item["candidate_value"] == 60
    )

    assert candidate["zoning_category"] == "מגורים א'"
    assert "מגורים ב'" in candidate["must_not_apply_to"]
    assert candidate["canonical_rule"] is False
    assert candidate["status"] == "not_promoted"


def test_between_roads_bonus_requires_proven_condition():
    result = harvest()
    candidate = next(item for item in result["rights_matrix_candidates"] if item["field"] == "between_roads_bonus_pct")

    assert candidate["candidate_value"] == 10
    assert candidate["canonical_rule"] is False
    assert "verified between-roads condition" in candidate["requires"]
    assert any("3m" in requirement for requirement in candidate["requires"])


def test_official_derivative_or_discovery_source_cannot_masquerade_as_primary_regulation():
    result = harvest()

    for occurrence in result["rights_corpus_occurrences"]:
        assert occurrence["authority_class"] in {
            "primary_statutory",
            "official_derivative",
            "official_decision",
            "commercial_discovery_only",
        }
        if occurrence["authority_class"] != "primary_statutory":
            assert occurrence["primary_plan_regulation"] is False
            assert occurrence["can_be_canonical"] is False


def test_calculation_basis_requires_verified_planning_lot_or_net_lot():
    result = harvest()
    basis = next(item for item in result["rights_matrix_candidates"] if item["field"] == "calculation_basis")

    assert basis["candidate_value"] == "approved_plan_lot_area"
    assert basis["canonical_rule"] is False
    assert "verified planning lot/net lot area" in basis["requires"]
    assert "primary statutory section 5.1" in basis["requires"]


def test_targeted_ocr_is_blocked_not_silently_run_without_engine():
    result = harvest()

    assert result["targeted_ocr"]["status"] == "blocked"
    assert "no OCR engine" in result["targeted_ocr"]["reason"]
    assert result["targeted_ocr"]["recommended_scope"]


def test_haifa_229h_rights_table_is_queued_for_human_review():
    result = harvest()
    review = next(item for item in result["review_queue"] if item["id"] == "haifa-229h-rights-table")

    assert review["title"] == "Needs review: Rights table"
    assert review["status"] == "needs_review"
    assert review["plan_number"] == "חפ/229/ה"
    assert review["approved_rule_status"] == "not_approved"
    assert "exact page/section/table" in review["required_confirmation"]
