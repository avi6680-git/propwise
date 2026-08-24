from __future__ import annotations

import json
import os
import re
from html import escape
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

import httpx
import psycopg
from psycopg.rows import dict_row
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.address_resolver import resolve_israel_address
from app.canonical_documents import haifa_229_harvest
from app.security import require_admin_auth

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - defensive fallback
    PdfReader = None


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REVIEW_DATA_ROOT = PROJECT_ROOT / "backend" / "data" / "review_console"
REVIEW_FACTS_PATH = REVIEW_DATA_ROOT / "review_facts.json"
REVIEWED_PATH = REVIEW_DATA_ROOT / "reviewed_documents.json"
DOCUMENT_CACHE_ROOT = REVIEW_DATA_ROOT / "documents"

TARGET_ADDRESSES = ["הקיבוצים 27, חיפה", "דגניה 10, חיפה"]
TARGET_PLAN = "חפ/229/ה"
VERIFICATION_LEVELS = {"machine_candidate", "human_verified", "professional_verified"}

router = APIRouter(prefix="/admin/review", tags=["admin-review"], dependencies=[Depends(require_admin_auth)])


def load_local_env(path: Path = PROJECT_ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_local_env()


class ReviewFactInput(BaseModel):
    document_id: str
    field: str
    value: str
    unit: str | None = None
    permit_number: str | None = None
    source_url: str | None = None
    document_date: str | None = None
    page_sheet: str | None = Field(default=None, alias="page")
    table_label: str | None = Field(default=None, alias="table")
    notes: str | None = None
    extraction_method: str = "human_review"
    confidence: float | None = None
    can_apply_to_property: bool = False
    applicability_scope: str | None = None
    verification_level: str = "machine_candidate"
    reviewer: str | None = None


class MarkReviewedInput(BaseModel):
    document_id: str
    reviewer: str
    page_sheet: str | None = None
    notes: str | None = None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def review_store_backend(path: Path) -> str:
    if path not in {REVIEW_FACTS_PATH, REVIEWED_PATH}:
        return "json"
    return os.getenv("REVIEW_STORE_BACKEND", "json").strip().lower()


def database_url() -> str | None:
    url = os.getenv("SUPABASE_DB_URL") or os.getenv("DATABASE_URL")
    if not url:
        return None
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def postgres_enabled(path: Path) -> bool:
    return review_store_backend(path) == "postgres" and bool(database_url())


def postgres_connect():
    url = database_url()
    if not url:
        raise RuntimeError("Postgres review store requires SUPABASE_DB_URL or DATABASE_URL")
    return psycopg.connect(url, row_factory=dict_row)


def load_facts_from_postgres() -> dict[str, Any]:
    with postgres_connect() as conn:
        with conn.cursor() as cur:
            cur.execute("select payload from review_facts order by updated_at, fact_id")
            return {"facts": [row["payload"] for row in cur.fetchall()]}


def load_reviewed_from_postgres() -> dict[str, Any]:
    with postgres_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select payload
                from review_events
                where event_type = 'mark_as_reviewed'
                order by created_at, id
                """
            )
            return {"reviewed": [row["payload"] for row in cur.fetchall()]}


def save_fact_to_postgres(fact: dict[str, Any]) -> None:
    with postgres_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into review_facts (
                  fact_id, document_id, field, permit_number, verification_level,
                  deleted, payload, updated_at
                )
                values (%s, %s, %s, %s, %s, %s, %s::jsonb, now())
                on conflict (fact_id) do update set
                  document_id = excluded.document_id,
                  field = excluded.field,
                  permit_number = excluded.permit_number,
                  verification_level = excluded.verification_level,
                  deleted = excluded.deleted,
                  payload = excluded.payload,
                  updated_at = now()
                """,
                (
                    fact["fact_id"],
                    fact["document_id"],
                    fact["field"],
                    fact.get("permit_number"),
                    fact["verification_level"],
                    fact.get("deleted", False),
                    json.dumps(fact, ensure_ascii=False),
                ),
            )
            cur.execute(
                """
                insert into review_events (event_type, document_id, fact_id, reviewer, payload)
                values (%s, %s, %s, %s, %s::jsonb)
                """,
                (
                    "save_fact",
                    fact["document_id"],
                    fact["fact_id"],
                    fact.get("reviewer"),
                    json.dumps(fact, ensure_ascii=False),
                ),
            )


def save_reviewed_to_postgres(event: dict[str, Any]) -> None:
    with postgres_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into review_events (event_type, document_id, fact_id, reviewer, payload)
                values (%s, %s, %s, %s, %s::jsonb)
                """,
                (
                    "mark_as_reviewed",
                    event["document_id"],
                    None,
                    event.get("reviewer"),
                    json.dumps(event, ensure_ascii=False),
                ),
            )


def file_sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def pdf_info(path: Path) -> dict[str, Any]:
    if PdfReader is None or not path.exists() or path.suffix.lower() != ".pdf":
        return {"pages": 1 if path.suffix.lower() in {".tif", ".tiff", ".png", ".jpg", ".jpeg"} else None, "text_available": False}
    try:
        reader = PdfReader(str(path))
        text = "".join((page.extract_text() or "")[:300] for page in reader.pages[:3])
        return {"pages": len(reader.pages), "text_available": bool(text.strip())}
    except Exception:
        return {"pages": None, "text_available": False}


def document_download_url(official_url: str) -> str | None:
    if not official_url:
        return None
    if official_url.lower().endswith((".pdf", ".tif", ".tiff", ".png", ".jpg", ".jpeg")):
        return official_url
    request_url = official_url.replace("{", "%7B").replace("}", "%7D")
    try:
        response = httpx.get(request_url, timeout=20, follow_redirects=True)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    match = re.search(r'href=["\'](https://handasi\.complot\.co\.il/handasi2016/cache/[^"\']+)["\']', response.text)
    return match.group(1) if match else None


def cache_document(document: dict[str, Any]) -> dict[str, Any]:
    official_url = document.get("official_url")
    document_id = (document.get("document_id") or "unknown").strip("{}").replace("/", "_")
    cached_matches = list(DOCUMENT_CACHE_ROOT.glob(f"{document_id}.*"))
    if cached_matches:
        local_path = cached_matches[0]
        info = pdf_info(local_path)
        return document | {
            "cache_status": "cached",
            "local_path": str(local_path),
            "sha256": file_sha256(local_path),
            "pages": info["pages"],
            "text_available": info["text_available"],
        }
    download_url = document_download_url(official_url) if official_url else None
    if not download_url:
        return document | {"cache_status": "blocked", "missing_requirement": "official downloadable URL not resolved"}

    suffix = Path(download_url.split("?")[0]).suffix or ".bin"
    local_path = DOCUMENT_CACHE_ROOT / f"{document_id}{suffix}"
    if not local_path.exists():
        try:
            response = httpx.get(download_url, timeout=30)
            response.raise_for_status()
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(response.content)
        except httpx.HTTPError:
            return document | {"cache_status": "blocked", "missing_requirement": "download failed from official URL"}

    info = pdf_info(local_path)
    return document | {
        "cache_status": "cached",
        "download_url": download_url,
        "local_path": str(local_path),
        "sha256": file_sha256(local_path),
        "pages": info["pages"],
        "text_available": info["text_available"],
    }


def review_signal_score(document: dict[str, Any]) -> tuple[float, list[str]]:
    title = (document.get("title") or "").lower()
    doc_type = document.get("type") or document.get("document_type")
    score = 0.15
    reasons: list[str] = []
    if document.get("building_file_number") == "664601":
        score += 0.15
        reasons.append("target building file 664601")
    if doc_type == "permit":
        score += 0.45
        reasons.append("official permit document")
    if doc_type == "approved_plan_or_drawing":
        score += 0.5
        reasons.append("approved drawing / garmoshka candidate")
    if doc_type == "decisions":
        score += 0.18
        reasons.append("may contain permit number or approval conditions")
    if doc_type == "form_4_5":
        score += 0.08
        reasons.append("occupancy/closure document, lower chance for area table")
    if any(term in title for term in ["היתר", "גרמושקה", "תכנית", "תוכנית"]):
        score += 0.12
        reasons.append("title contains permit/drawing signal")
    if any(term in title for term in ["שטחים", "חישוב", "טבלה"]):
        score += 0.2
        reasons.append("title contains area-table signal")
    if document.get("cache_status") == "cached":
        score += 0.05
        reasons.append("cached official file available")
    return min(score, 0.96), reasons or ["manual review required"]


def suggested_pages(document: dict[str, Any]) -> list[dict[str, Any]]:
    doc_type = document.get("type") or document.get("document_type")
    score, reasons = review_signal_score(document)
    if doc_type in {"permit", "approved_plan_or_drawing"}:
        return [
            {
                "page_sheet": "1",
                "confidence": round(score, 2),
                "reason": "possible permit title block / approval stamp; " + "; ".join(reasons),
            },
            {
                "page_sheet": "manual",
                "confidence": round(max(score - 0.12, 0.35), 2),
                "reason": "look for area table or calculation block before targeted OCR",
            },
        ]
    if doc_type == "form_4_5":
        return [{"page_sheet": "1", "confidence": round(score, 2), "reason": "possible occupancy/form reference; " + "; ".join(reasons)}]
    if document.get("plan_number") == TARGET_PLAN:
        return [{"page_sheet": "manual", "confidence": 0.72, "reason": "Needs review: Rights table"}]
    return [{"page_sheet": "manual", "confidence": round(score, 2), "reason": "classification requires reviewer selection; " + "; ".join(reasons)}]


def rank_664601_review_pages(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for document in documents:
        if document.get("building_file_number") != "664601":
            continue
        for page in document["suggested_pages"]:
            candidates.append(
                {
                    "document_id": document["document_id"],
                    "document_title": document["title"],
                    "permit_or_plan_number": document.get("permit_or_plan_number"),
                    "page_sheet": page["page_sheet"],
                    "confidence": page["confidence"],
                    "reason": page["reason"],
                }
            )
    candidates.sort(key=lambda item: item["confidence"], reverse=True)
    return candidates[:8]


def permit_review_documents(use_live_cache: bool = False) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for address in TARGET_ADDRESSES:
        resolved = resolve_israel_address(address, use_live_sources=False)
        current = resolved["current_building"]
        extraction = current["approved_permit_extraction"]
        for document in current["document_inventory"]:
            record = {
                "document_id": document["document_id"],
                "document_type": document["type"],
                "type": document["type"],
                "title": document["title"],
                "official_url": document["official_url"],
                "source": document["source"],
                "date": document["date"],
                "permit_or_plan_number": document["application_number"],
                "building_file_number": current["building_file"].get("building_file_number"),
                "address": resolved["normalized_address"],
                "review_reason": "approved_permit_extraction.needs_review",
                "facts_pending": len(extraction["extraction_attempts"]),
                "pages": None,
                "text_available": False,
                "sha256": document.get("sha256"),
            }
            documents.append(cache_document(record) if use_live_cache else record)
    return documents


def planning_review_documents() -> list[dict[str, Any]]:
    harvest = haifa_229_harvest(fetched_at="2026-08-24T00:00:00+00:00")
    review_item = next(item for item in harvest["review_queue"] if item["plan_number"] == TARGET_PLAN)
    documents = []
    for candidate in review_item["candidate_documents"]:
        documents.append(
            {
                "document_id": candidate.get("document_id") or f"{TARGET_PLAN}-missing",
                "document_type": "planning_rights_table",
                "type": "planning_rights_table",
                "title": review_item["title"],
                "official_url": None,
                "source": {"name": "Haifa 229 canonical document queue", "classification": "planning_official_review"},
                "date": None,
                "permit_or_plan_number": TARGET_PLAN,
                "plan_number": TARGET_PLAN,
                "address": None,
                "review_reason": review_item["reason"],
                "facts_pending": 1,
                "pages": None,
                "text_available": False,
                "sha256": None,
                "cache_status": candidate.get("status"),
                "missing_requirement": candidate.get("required_document") or review_item["reason"],
            }
        )
    return documents


def build_review_documents(use_live_cache: bool = False) -> list[dict[str, Any]]:
    documents = permit_review_documents(use_live_cache=use_live_cache) + planning_review_documents()
    for document in documents:
        document["suggested_pages"] = suggested_pages(document)
    return documents


def load_facts(path: Path = REVIEW_FACTS_PATH) -> dict[str, Any]:
    if postgres_enabled(path):
        try:
            return load_facts_from_postgres()
        except psycopg.Error:
            return read_json(path, {"facts": []})
    return read_json(path, {"facts": []})


def load_reviewed(path: Path = REVIEWED_PATH) -> dict[str, Any]:
    if postgres_enabled(path):
        try:
            return load_reviewed_from_postgres()
        except psycopg.Error:
            return read_json(path, {"reviewed": []})
    return read_json(path, {"reviewed": []})


def mark_document_reviewed(payload: MarkReviewedInput, path: Path = REVIEWED_PATH) -> dict[str, Any]:
    if not payload.document_id or not payload.reviewer:
        raise ValueError("Mark reviewed requires document_id and reviewer")
    store = load_reviewed(path)
    event = {
        "document_id": payload.document_id,
        "reviewer": payload.reviewer,
        "page_sheet": payload.page_sheet,
        "notes": payload.notes,
        "reviewed_at": now_iso(),
        "action": "mark_as_reviewed",
    }
    store["reviewed"].append(event)
    if postgres_enabled(path):
        try:
            save_reviewed_to_postgres(event)
        except psycopg.Error:
            write_json(path, store)
    else:
        write_json(path, store)
    return event


def save_fact(payload: ReviewFactInput, path: Path = REVIEW_FACTS_PATH) -> dict[str, Any]:
    if payload.verification_level not in VERIFICATION_LEVELS:
        raise ValueError("Invalid verification_level")
    if payload.verification_level in {"human_verified", "professional_verified"}:
        if not payload.reviewer or not payload.page_sheet or not payload.table_label or not payload.document_id:
            raise ValueError("Verified fact requires reviewer, source_document_id, page/sheet and exact label/table")

    store = load_facts(path)
    fact_id = f"{payload.document_id}:{payload.field}"
    existing = next((fact for fact in store["facts"] if fact["fact_id"] == fact_id and not fact.get("deleted")), None)
    timestamp = now_iso()
    new_fact = {
        "fact_id": fact_id,
        "document_id": payload.document_id,
        "field": payload.field,
        "permit_number": payload.permit_number,
        "candidate_value": payload.value if payload.verification_level == "machine_candidate" else None,
        "verified_value": payload.value if payload.verification_level != "machine_candidate" else None,
        "unit": payload.unit,
        "source_url": payload.source_url,
        "document_date": payload.document_date,
        "page_sheet": payload.page_sheet,
        "exact_label_table": payload.table_label,
        "notes": payload.notes,
        "extraction_method": payload.extraction_method,
        "confidence": payload.confidence,
        "can_apply_to_property": payload.can_apply_to_property,
        "applicability_scope": payload.applicability_scope,
        "verification_level": payload.verification_level,
        "reviewer": payload.reviewer,
        "timestamp": timestamp,
        "source_document_id": payload.document_id,
        "evidence": [
            {
                "source_document_id": payload.document_id,
                "source_url": payload.source_url,
                "page_sheet": payload.page_sheet,
                "exact_label_table": payload.table_label,
                "permit_number": payload.permit_number,
                "reviewer": payload.reviewer,
                "verified_at": timestamp if payload.verification_level != "machine_candidate" else None,
            }
        ],
        "history": [],
        "deleted": False,
    }
    if existing:
        existing["history"].append({key: value for key, value in existing.items() if key != "history"} | {"changed_at": timestamp})
        existing.update(new_fact | {"history": existing["history"]})
        saved = existing
    else:
        store["facts"].append(new_fact)
        saved = new_fact
    if postgres_enabled(path):
        try:
            save_fact_to_postgres(saved)
        except psycopg.Error:
            write_json(path, store)
    else:
        write_json(path, store)
    return saved


def mark_fact_deleted(fact_id: str, reviewer: str, path: Path = REVIEW_FACTS_PATH) -> dict[str, Any]:
    store = load_facts(path)
    fact = next((item for item in store["facts"] if item["fact_id"] == fact_id and not item.get("deleted")), None)
    if not fact:
        raise ValueError("Fact not found")
    timestamp = now_iso()
    fact["history"].append({key: value for key, value in fact.items() if key != "history"} | {"changed_at": timestamp})
    fact["deleted"] = True
    fact["deleted_by"] = reviewer
    fact["deleted_at"] = timestamp
    if postgres_enabled(path):
        try:
            save_fact_to_postgres(fact)
        except psycopg.Error:
            write_json(path, store)
    else:
        write_json(path, store)
    return fact


def review_summary(use_live_cache: bool = False) -> dict[str, Any]:
    facts = load_facts()["facts"]
    reviewed = load_reviewed()["reviewed"]
    documents = build_review_documents(use_live_cache=use_live_cache)
    verified_by_doc: dict[str, int] = {}
    for fact in facts:
        if fact.get("deleted") or fact["verification_level"] == "machine_candidate":
            continue
        key = f"{fact['document_id']}::{fact.get('permit_number') or ''}"
        verified_by_doc[key] = verified_by_doc.get(key, 0) + 1
    for document in documents:
        doc_key = f"{document['document_id']}::{document.get('permit_or_plan_number') or ''}"
        document["facts_verified"] = verified_by_doc.get(doc_key, 0)
        document["facts_pending"] = document.get("facts_pending", 0)
        document["review_events"] = [event for event in reviewed if event["document_id"] == document["document_id"]]
        document["reviewed"] = bool(document["review_events"])
    return {"documents": documents, "facts": facts, "reviewed": reviewed, "ranked_664601_pages": rank_664601_review_pages(documents)}


def render_review_console(use_live_cache: bool = False) -> str:
    summary = review_summary(use_live_cache=use_live_cache)
    rows = []
    for document in summary["documents"]:
        pages = document.get("pages") or "unknown"
        suggested = "<br>".join(
            f"{escape(item['page_sheet'])} ({item['confidence']:.2f}) — {escape(item['reason'])}" for item in document["suggested_pages"]
        )
        url = document.get("official_url") or ""
        link = f'<a href="{escape(url)}" target="_blank">source</a>' if url else "missing official URL"
        document_id = escape(document["document_id"])
        page_for_fact = escape(document["suggested_pages"][0]["page_sheet"])
        table_for_fact = "טבלת שטחים / מספר היתר"
        reviewed_label = "Reviewed" if document.get("reviewed") else "Mark as reviewed"
        rows.append(
            f"<tr><td>{escape(document.get('title') or document['document_id'])}</td><td>{escape(str(pages))}</td>"
            f"<td>{suggested}</td><td>{document.get('facts_pending', 0)}</td>"
            f"<td>{document.get('facts_verified', 0)}</td><td>{escape(str(document.get('permit_or_plan_number')))}</td>"
            f"<td>{escape(str(document.get('document_type')))}</td><td>{link}</td>"
            f"<td><button type=\"button\" class=\"reviewBtn\" data-doc=\"{document_id}\">{reviewed_label}</button>"
            f"<button type=\"button\" class=\"factBtn\" data-doc=\"{document_id}\" data-page=\"{page_for_fact}\" data-table=\"{escape(table_for_fact)}\">Create verified fact</button></td></tr>"
        )
    ranked_rows = []
    for item in summary["ranked_664601_pages"]:
        ranked_rows.append(
            f"<tr><td>{escape(item['document_title'])}</td><td>{escape(str(item.get('permit_or_plan_number')))}</td>"
            f"<td>{escape(item['page_sheet'])}</td><td>{item['confidence']:.2f}</td><td>{escape(item['reason'])}</td></tr>"
        )
    return f"""
<!doctype html>
<html lang="he" dir="rtl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PropWise Admin Review</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; background: #f7f8fa; color: #1f2933; }}
    h1 {{ margin: 0 0 16px; }}
    table {{ width: 100%; border-collapse: collapse; background: white; }}
    th, td {{ border: 1px solid #d8dde6; padding: 8px; text-align: right; vertical-align: top; }}
    th {{ background: #edf1f7; }}
    button {{ margin: 2px; cursor: pointer; }}
    form {{ margin-top: 20px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; background: white; padding: 16px; border: 1px solid #d8dde6; }}
    input, select, textarea, button {{ font: inherit; padding: 8px; }}
    textarea {{ grid-column: span 3; }}
  </style>
</head>
<body>
  <h1>PropWise Document Review Console</h1>
  <h2>תיק 664601 — עמודים חשודים לבדיקה</h2>
  <table>
    <thead><tr><th>Document</th><th>Permit/Application</th><th>Page/Sheet</th><th>Confidence</th><th>Reason</th></tr></thead>
    <tbody>{''.join(ranked_rows)}</tbody>
  </table>
  <table>
    <thead><tr><th>Document</th><th>Pages</th><th>Suggested Pages</th><th>Facts Pending</th><th>Facts Verified</th><th>Permit/Plan</th><th>Type</th><th>Source</th><th>Actions</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
  <form id="factForm">
    <input name="document_id" placeholder="source_document_id" required />
    <input name="field" placeholder="field" required />
    <input name="value" placeholder="value" required />
    <input name="unit" placeholder="unit" />
    <input name="permit_number" placeholder="permit/application number" />
    <input name="source_url" placeholder="source URL" />
    <input name="document_date" placeholder="document date" />
    <input name="page" placeholder="page/sheet" />
    <input name="table" placeholder="exact label/table" />
    <input name="confidence" placeholder="confidence 0-1" />
    <input name="applicability_scope" placeholder="applicability scope" />
    <select name="verification_level">
      <option value="machine_candidate">machine_candidate</option>
      <option value="human_verified">human_verified</option>
      <option value="professional_verified">professional_verified</option>
    </select>
    <label><input type="checkbox" name="can_apply_to_property" value="true" /> can apply to whole property</label>
    <input name="reviewer" placeholder="reviewer" />
    <textarea name="notes" placeholder="notes"></textarea>
    <button type="submit">Create verified fact</button>
  </form>
  <script>
    document.querySelectorAll('.factBtn').forEach(function (button) {{
      button.addEventListener('click', function () {{
        const form = document.getElementById('factForm');
        form.document_id.value = button.dataset.doc;
        form.page.value = button.dataset.page;
        form.table.value = button.dataset.table;
        form.verification_level.value = 'human_verified';
        form.field.focus();
      }});
    }});
    document.querySelectorAll('.reviewBtn').forEach(function (button) {{
      button.addEventListener('click', async function () {{
        const reviewer = prompt('Reviewer');
        if (!reviewer) return;
        const response = await fetch('/admin/review/reviewed', {{
          method: 'POST',
          headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{document_id: button.dataset.doc, reviewer: reviewer}})
        }});
        if (!response.ok) {{
          alert(await response.text());
          return;
        }}
        location.reload();
      }});
    }});
    document.getElementById('factForm').addEventListener('submit', async function (event) {{
      event.preventDefault();
      const data = Object.fromEntries(new FormData(event.target).entries());
      data.can_apply_to_property = data.can_apply_to_property === 'true';
      if (data.confidence) data.confidence = Number(data.confidence);
      const response = await fetch('/admin/review/facts', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify(data)
      }});
      if (!response.ok) {{
        alert(await response.text());
        return;
      }}
      location.reload();
    }});
  </script>
</body>
</html>
"""


@router.get("", response_class=HTMLResponse)
def admin_review_console(cache: bool = Query(default=False)):
    return HTMLResponse(render_review_console(use_live_cache=cache))


@router.get("/api")
def admin_review_api(cache: bool = Query(default=False)):
    return review_summary(use_live_cache=cache)


@router.post("/facts")
def create_review_fact(payload: ReviewFactInput):
    try:
        return save_fact(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/reviewed")
def create_reviewed_mark(payload: MarkReviewedInput):
    try:
        return mark_document_reviewed(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/facts/{fact_id:path}")
def delete_review_fact(fact_id: str, reviewer: str):
    try:
        return mark_fact_deleted(fact_id, reviewer)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
