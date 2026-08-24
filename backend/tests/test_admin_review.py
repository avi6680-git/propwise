from pathlib import Path
import base64

from fastapi.testclient import TestClient

from app.admin_review import (
    MarkReviewedInput,
    ReviewFactInput,
    build_review_documents,
    load_facts,
    load_reviewed,
    mark_document_reviewed,
    mark_fact_deleted,
    review_summary,
    save_fact,
)
from app.main import app


def test_review_console_lists_needs_review_documents():
    summary = review_summary(use_live_cache=False)
    documents = summary["documents"]

    assert any(document.get("building_file_number") == "664601" for document in documents)
    assert any(document.get("building_file_number") == "572035" for document in documents)
    assert any(document.get("plan_number") == "חפ/229/ה" for document in documents)
    assert all("suggested_pages" in document for document in documents)


def test_admin_review_page_opens_locally():
    client = TestClient(app)
    response = client.get("/admin/review")

    assert response.status_code == 200
    assert "PropWise Document Review Console" in response.text
    assert "Facts Pending" in response.text
    assert "Mark as reviewed" in response.text
    assert "Create verified fact" in response.text


def test_admin_review_requires_basic_auth_when_configured(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "propwise")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret")
    client = TestClient(app)

    response = client.get("/admin/review")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Basic realm="PropWise Admin"'


def test_admin_review_accepts_basic_auth_when_configured(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "propwise")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret")
    token = base64.b64encode(b"propwise:secret").decode("ascii")
    client = TestClient(app)

    response = client.get("/admin/review", headers={"Authorization": f"Basic {token}"})

    assert response.status_code == 200
    assert "PropWise Document Review Console" in response.text


def test_664601_suggested_pages_are_ranked_with_confidence_and_reason():
    summary = review_summary(use_live_cache=False)
    ranked = summary["ranked_664601_pages"]

    assert 3 <= len(ranked) <= 8
    assert ranked == sorted(ranked, key=lambda item: item["confidence"], reverse=True)
    assert all(item["document_id"] for item in ranked)
    assert all(item["page_sheet"] for item in ranked)
    assert all(item["reason"] for item in ranked)
    assert all(0 < item["confidence"] <= 1 for item in ranked)
    assert any("permit" in item["reason"] for item in ranked)


def test_verified_fact_requires_source_page_and_label(tmp_path: Path):
    path = tmp_path / "facts.json"
    payload = ReviewFactInput(
        document_id="{DOC}",
        field="approved_total_area_sqm",
        value="120",
        verification_level="human_verified",
        reviewer="admin",
    )

    try:
        save_fact(payload, path=path)
        assert False, "verified fact without page/label must fail"
    except ValueError as exc:
        assert "page/sheet" in str(exc)


def test_reviewer_approval_is_saved_auditably(tmp_path: Path):
    path = tmp_path / "facts.json"
    fact = save_fact(
        ReviewFactInput(
            document_id="{DOC}",
            field="approved_units",
            value="4",
            unit="units",
            page="1",
            table="טבלת שטחים",
            verification_level="human_verified",
            reviewer="avikoren",
        ),
        path=path,
    )

    assert fact["verification_level"] == "human_verified"
    assert fact["reviewer"] == "avikoren"
    assert fact["source_document_id"] == "{DOC}"
    assert fact["page_sheet"] == "1"
    assert fact["exact_label_table"] == "טבלת שטחים"
    assert fact["timestamp"]


def test_mark_as_reviewed_is_saved_auditably(tmp_path: Path):
    path = tmp_path / "reviewed.json"
    event = mark_document_reviewed(
        MarkReviewedInput(document_id="{DOC}", reviewer="admin", page="1", notes="checked title block"),
        path=path,
    )
    store = load_reviewed(path)

    assert event["action"] == "mark_as_reviewed"
    assert event["document_id"] == "{DOC}"
    assert event["reviewer"] == "admin"
    assert event["reviewed_at"]
    assert store["reviewed"][0]["notes"] == "checked title block"


def test_machine_candidate_never_becomes_verified_by_itself(tmp_path: Path):
    path = tmp_path / "facts.json"
    fact = save_fact(
        ReviewFactInput(
            document_id="{DOC}",
            field="approved_floors",
            value="2",
            verification_level="machine_candidate",
        ),
        path=path,
    )

    assert fact["verification_level"] == "machine_candidate"
    assert fact["candidate_value"] == "2"
    assert fact["verified_value"] is None
    assert fact["reviewer"] is None


def test_changed_value_keeps_version_history(tmp_path: Path):
    path = tmp_path / "facts.json"
    base = ReviewFactInput(
        document_id="{DOC}",
        field="approved_units",
        value="4",
        unit="units",
        page="1",
        table="טבלת שטחים",
        verification_level="human_verified",
        reviewer="reviewer1",
    )
    changed = ReviewFactInput(
        document_id="{DOC}",
        field="approved_units",
        value="5",
        unit="units",
        page="1",
        table="טבלת שטחים",
        verification_level="human_verified",
        reviewer="reviewer2",
    )

    save_fact(base, path=path)
    fact = save_fact(changed, path=path)

    assert fact["verified_value"] == "5"
    assert len(fact["history"]) == 1
    assert fact["history"][0]["verified_value"] == "4"
    assert fact["history"][0]["reviewer"] == "reviewer1"


def test_deleted_review_keeps_original_evidence(tmp_path: Path):
    path = tmp_path / "facts.json"
    save_fact(
        ReviewFactInput(
            document_id="{DOC}",
            field="approved_main_area_sqm",
            value="100",
            unit="sqm",
            page="2",
            table="טבלת שטחים",
            verification_level="professional_verified",
            reviewer="engineer",
        ),
        path=path,
    )
    deleted = mark_fact_deleted("{DOC}:approved_main_area_sqm", "admin", path=path)
    store = load_facts(path)

    assert deleted["deleted"] is True
    assert deleted["deleted_by"] == "admin"
    assert store["facts"][0]["history"][0]["verified_value"] == "100"
    assert store["facts"][0]["history"][0]["source_document_id"] == "{DOC}"


def test_build_review_documents_has_pending_and_verified_columns():
    documents = build_review_documents(use_live_cache=False)

    assert documents
    for document in documents:
        assert "facts_pending" in document
        assert "document_id" in document
        assert "document_type" in document
