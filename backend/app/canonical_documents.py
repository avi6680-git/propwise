from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover - defensive fallback for minimal runtimes
    PdfReader = None


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENT_CACHE_ROOT = PROJECT_ROOT / "backend" / "data" / "canonical_documents"

HAIFA_229_DOCUMENTS: list[dict[str, Any]] = [
    {
        "plan_number": "חפ/229",
        "document_type": "regulations",
        "document_title": "תוכנית מתאר של העיר חיפה",
        "official_url": None,
        "document_id": None,
        "publication_status_date": None,
        "local_path": None,
        "acquisition_status": "blocked",
        "missing_requirement": "Direct official Mavat/RMI approved regulations URL for חפ/229.",
        "discovery_sources": [
            "https://www.tabainfo.co.il/entity/התחדשות%20עירונית%20-%20מתחם%20ברל%20כצנלסון-3075060",
        ],
    },
    {
        "plan_number": "חפ/229/ה",
        "document_type": "regulations",
        "document_title": "קביעת שטחי בניה המותרים במרחב התכנון של חיפה",
        "official_url": None,
        "document_id": "3065808",
        "publication_status_date": "1984-02-02",
        "local_path": None,
        "acquisition_status": "blocked",
        "missing_requirement": (
            "Mavat/RMI record indicates approved regulations exist, but no direct official PDF URL "
            "was resolved. Need manual retrieval of הוראות התכנית - מאושרות - חתום."
        ),
        "discovery_sources": [
            "https://www.tabainfo.co.il/entity/קביעת%20שטחי%20בניה%20המותרים%20במרחב%20התכנון%20של%20חיפה.-3065808",
            "https://www.tabanow.co.il/תבע/חיפה/חפ/229ה",
        ],
    },
    {
        "plan_number": "חפ/229/ה/1",
        "document_type": "regulations",
        "document_title": "קביעת תוספת בניה",
        "official_url": "https://apps.land.gov.il/IturTabotData/takanonim/haifa/3005254.pdf",
        "document_id": "3005254",
        "publication_status_date": "2005-03-29",
        "local_path": "backend/data/canonical_documents/haifa_229_family/haf_229_h_1_regulations_3005254.pdf",
        "acquisition_status": "found",
        "missing_requirement": None,
        "discovery_sources": [
            "https://ramibox.com/taba/3005254/",
        ],
    },
    {
        "plan_number": "חפ/229/י",
        "document_type": "regulations",
        "document_title": "אופן חישוב שטח הבניה למגורים במרחב התכנון המקומי חיפה",
        "official_url": None,
        "document_id": None,
        "publication_status_date": None,
        "local_path": None,
        "acquisition_status": "blocked",
        "missing_requirement": "Direct official approved regulations URL not resolved.",
        "discovery_sources": [
            "https://www.tabainfo.co.il/entity/שטחי%20שירות%2C%20עליות%20גג%2C%20מרתפים%20וגזוזטראות%20במבני%20מגורים.-3077342",
        ],
    },
    {
        "plan_number": "חפ/229/י/1",
        "document_type": "regulations",
        "document_title": "תיקון מס' 1 לאופן חישוב שטח הבניה לאכסדרות וגזוזטראות",
        "official_url": None,
        "document_id": None,
        "publication_status_date": None,
        "local_path": None,
        "acquisition_status": "blocked",
        "missing_requirement": "Direct official approved regulations URL not resolved.",
        "discovery_sources": [
            "https://www.tabainfo.co.il/entity/שטחי%20שירות%2C%20עליות%20גג%2C%20מרתפים%20וגזוזטראות%20במבני%20מגורים.-3077342",
        ],
    },
    {
        "plan_number": "חפ/מק/229י/2",
        "document_type": "regulations",
        "document_title": "גזוזטראות",
        "official_url": None,
        "document_id": None,
        "publication_status_date": None,
        "local_path": None,
        "acquisition_status": "blocked",
        "missing_requirement": "Direct official approved regulations URL not resolved.",
        "discovery_sources": [
            "https://www.tabainfo.co.il/entity/שטחי%20שירות%2C%20עליות%20גג%2C%20מרתפים%20וגזוזטראות%20במבני%20מגורים.-3077342",
        ],
    },
    {
        "plan_number": "חפ/229/י/5",
        "document_type": "regulations",
        "document_title": "שטחי שירות, עליות גג, מרתפים וגזוזטראות במבני מגורים",
        "official_url": None,
        "document_id": "3077342",
        "publication_status_date": "2012-03-07",
        "local_path": None,
        "acquisition_status": "blocked",
        "missing_requirement": "Direct official RMI URL tested with document_id 3077342 returned 404.",
        "discovery_sources": [
            "https://www.tabainfo.co.il/entity/שטחי%20שירות%2C%20עליות%20גג%2C%20מרתפים%20וגזוזטראות%20במבני%20מגורים.-3077342",
        ],
    },
    {
        "plan_number": "304-0153056",
        "document_type": "regulations",
        "document_title": "תכנית מאוחרת הכוללת קומפילציה וקשרים למשפחת חפ/229",
        "official_url": "https://apps.land.gov.il/IturTabotData/takanonim/haifa/3008804.pdf",
        "document_id": "3008804",
        "publication_status_date": None,
        "local_path": "backend/data/canonical_documents/haifa_229_family/plan_304_0153056_regulations_3008804.pdf",
        "acquisition_status": "found",
        "missing_requirement": None,
        "discovery_sources": [
            "https://ramibox.com/taba/3008804/",
        ],
    },
]

SUPPORTING_DOCUMENTS: list[dict[str, Any]] = [
    {
        "plan_number": "חפ/922",
        "document_type": "regulations",
        "document_title": "תקנון חפ/922",
        "official_url": "https://apps.land.gov.il/IturTabotData/takanonim/haifa/3000922.pdf",
        "document_id": "3000922",
        "publication_status_date": "1970-11-05",
        "local_path": "backend/data/canonical_documents/haifa_922/haf_922_regulations_3000922.pdf",
        "acquisition_status": "found",
        "missing_requirement": None,
        "discovery_sources": ["https://www.tabanow.co.il/תבע/חיפה/חפ/922"],
    },
    {
        "plan_number": "חפ/922",
        "document_type": "plan_map",
        "document_title": "תשריט חפ/922",
        "official_url": "https://apps.land.gov.il/IturTabotData/tabot/haifa/3000922.pdf",
        "document_id": "3000922-map",
        "publication_status_date": "1970-11-05",
        "local_path": "backend/data/canonical_documents/haifa_922/haf_922_map_3000922.pdf",
        "acquisition_status": "found",
        "missing_requirement": None,
        "discovery_sources": ["https://www.tabanow.co.il/תבע/חיפה/חפ/922"],
    },
]

HAIFA_229_RELATIONS: list[dict[str, str]] = [
    {"from_plan": "חפ/229/ה", "relation": "changes", "to_plan": "חפ/1400"},
    {"from_plan": "חפ/229/ה/1", "relation": "changes", "to_plan": "חפ/229/ה"},
    {"from_plan": "חפ/229/י", "relation": "modifies", "to_plan": "חפ/229/ה"},
    {"from_plan": "חפ/229/י/1", "relation": "modifies", "to_plan": "חפ/229/י"},
    {"from_plan": "חפ/מק/229י/2", "relation": "modifies", "to_plan": "חפ/229/י"},
    {"from_plan": "חפ/229/י/5", "relation": "modifies", "to_plan": "חפ/229/י"},
    {"from_plan": "304-0153056", "relation": "subject_to", "to_plan": "חפ/229/ה"},
    {"from_plan": "304-0153056", "relation": "subject_to", "to_plan": "חפ/229/י/5"},
]

HAIFA_229_RIGHTS_CORPUS_OCCURRENCES: list[dict[str, Any]] = [
    {
        "plan_number": "חפ/229/ה",
        "authority_class": "commercial_discovery_only",
        "document_role": "official_decision_mirror",
        "source_url": "https://nadlano.co.il/court-decisions/1105-21-1106-21",
        "source_title": "1105/21@1106/21 - decision mirror",
        "zoning_category": "מגורים א'",
        "percentage": 60,
        "unit": "pct",
        "calculation_basis": "שטח החלקה / המגרש לפי תיאור ההחלטה",
        "lot_conditions": ["ייעוד החלקה למגורים א'"],
        "number_of_floors": None,
        "modifiers": ["חפ/229/ה/1"],
        "exact_source": {"page": None, "section": "סעיפים 7-8", "table": None},
        "primary_plan_regulation": False,
        "can_be_canonical": False,
        "confidence": 0.35,
    },
    {
        "plan_number": "חפ/229/ה/1",
        "authority_class": "commercial_discovery_only",
        "document_role": "official_decision_mirror",
        "source_url": "https://lawbuzz.co.il/court-decisions/1121-20-רות-וזאב-בלומנפלד-נ-ועדה-מקומית-לתכנ/",
        "source_title": "1121/20 - decision mirror",
        "zoning_category": None,
        "percentage": 6,
        "unit": "pct",
        "calculation_basis": "10% מזכויות הבניה לפי חפ/229/ה/1, מוצג כמחלוקת על 6% כאשר בסיס הזכויות הוא 60%",
        "lot_conditions": ["מגרש בין דרכים", "התנאים צריכים להיות מוכחים לפי התכנית"],
        "number_of_floors": None,
        "modifiers": [],
        "exact_source": {"page": None, "section": "סעיפים 17-20", "table": None},
        "primary_plan_regulation": False,
        "can_be_canonical": False,
        "confidence": 0.34,
    },
    {
        "plan_number": "חפ/229/ה",
        "authority_class": "commercial_discovery_only",
        "document_role": "legal_quote_mirror",
        "source_url": "https://lawbuzz.co.il/court-decisions/1010-21-אביהו-האן-נ-ועדה-מקומית-לתוב-חיפה/",
        "source_title": "1010/21 - section 5.1 quote mirror",
        "zoning_category": None,
        "percentage": None,
        "unit": None,
        "calculation_basis": "שטח מגרש שנוצר כתוצאה מתכנית בניין עיר מאושרת, אלא אם נאמר אחרת בתקנות תכנית מאושרת",
        "lot_conditions": ["נדרש מגרש מאושר / net planning lot"],
        "number_of_floors": None,
        "modifiers": [],
        "exact_source": {"page": None, "section": "סעיף 5.1, מצוטט בהחלטה/פסק דין", "table": None},
        "primary_plan_regulation": False,
        "can_be_canonical": False,
        "confidence": 0.32,
    },
    {
        "plan_number": "חפ/229/ה/1",
        "authority_class": "commercial_discovery_only",
        "document_role": "official_decision_mirror",
        "source_url": "https://nadlano.co.il/court-decisions/1232-19",
        "source_title": "1232/19 - decision mirror",
        "zoning_category": None,
        "percentage": 10,
        "unit": "pct",
        "calculation_basis": "תוספת למגרש בין דרכים לפי חפ/229/ה/1",
        "lot_conditions": [
            "מגרש הגובל לאורך שתיים או יותר מצלעותיו עם דרכים מאושרות",
            "זווית בין דרכים אינה גדולה מ-150 מעלות",
            "מרחק בין קווי בניין מעבר הדרך לא יקטן מ-11 מ'",
            "רוחב כל אחת מן הדרכים לא יפחת מ-3 מ'",
        ],
        "number_of_floors": None,
        "modifiers": [],
        "exact_source": {"page": None, "section": "סעיפים 51-53", "table": None},
        "primary_plan_regulation": False,
        "can_be_canonical": False,
        "confidence": 0.36,
    },
]

HAIFA_229_RIGHTS_MATRIX_CANDIDATES: list[dict[str, Any]] = [
    {
        "zoning_category": "מגורים א'",
        "field": "main_building_area_pct",
        "candidate_value": 60,
        "unit": "pct",
        "status": "not_promoted",
        "promotion_reason": "Only commercial discovery mirrors found; no primary statutory source or independent official URLs.",
        "authority_class": "commercial_discovery_only",
        "canonical_rule": False,
        "applies_to_zoning_categories": ["מגורים א'"],
        "must_not_apply_to": ["מגורים ב'", "מגורים ג'", "מגורים ד'"],
        "requires": ["verified zoning category", "verified planning lot/net lot basis", "primary statutory page/table/section"],
        "supporting_occurrence_indexes": [0],
        "confidence": 0.35,
    },
    {
        "zoning_category": "מגרש בין דרכים",
        "field": "between_roads_bonus_pct",
        "candidate_value": 10,
        "unit": "pct",
        "status": "not_promoted",
        "promotion_reason": "Official regulation PDF is cached but scanned; exact section needs OCR/manual review before canonical promotion.",
        "authority_class": "commercial_discovery_only",
        "canonical_rule": False,
        "applies_to_zoning_categories": [],
        "must_not_apply_to": [],
        "requires": [
            "verified between-roads condition",
            "angle <= 150 degrees where roads meet",
            "distance between opposing building lines >= 11m",
            "each bordering road width >= 3m",
            "primary statutory page/section",
        ],
        "supporting_occurrence_indexes": [1, 3],
        "confidence": 0.36,
    },
    {
        "zoning_category": "כל אזורי מגורים",
        "field": "calculation_basis",
        "candidate_value": "approved_plan_lot_area",
        "unit": "rule",
        "status": "not_promoted",
        "promotion_reason": "Section 5.1 is currently available only as a mirror quote; primary statutory source is missing.",
        "authority_class": "commercial_discovery_only",
        "canonical_rule": False,
        "applies_to_zoning_categories": ["מגורים א'", "מגורים ב'", "מגורים ג'", "מגורים ד'"],
        "must_not_apply_to": [],
        "requires": ["verified planning lot/net lot area", "primary statutory section 5.1"],
        "supporting_occurrence_indexes": [2],
        "confidence": 0.32,
    },
]

CANONICAL_REVIEW_QUEUE: list[dict[str, Any]] = [
    {
        "id": "haifa-229h-rights-table",
        "title": "Needs review: Rights table",
        "status": "needs_review",
        "plan_number": "חפ/229/ה",
        "review_target": "rights_table",
        "reason": (
            "חפ/229/ה appears to govern Haifa residential building percentages, but the primary "
            "approved regulations PDF has not been acquired as a directly verifiable official file."
        ),
        "candidate_documents": [
            {
                "plan_number": "חפ/229/ה",
                "document_id": "3065808",
                "status": "blocked_until_official_pdf_retrieved",
                "required_document": "הוראות התכנית - מאושרות - חתום",
            },
            {
                "plan_number": "חפ/229/ה/1",
                "document_id": "3005254",
                "status": "cached_scanned_official_pdf",
                "local_path": "backend/data/canonical_documents/haifa_229_family/haf_229_h_1_regulations_3005254.pdf",
                "recommended_pages": [1, 2],
            },
            {
                "plan_number": "304-0153056",
                "document_id": "3008804",
                "status": "cached_scanned_official_pdf",
                "local_path": "backend/data/canonical_documents/haifa_229_family/plan_304_0153056_regulations_3008804.pdf",
                "recommended_pages": "manual_review_required_for_229_references",
            },
        ],
        "required_confirmation": [
            "official document identity",
            "exact page/section/table",
            "residential zone row",
            "calculation basis",
            "lot-condition modifiers",
        ],
        "approved_rule_status": "not_approved",
        "reusable_scope": "haifa_planning_knowledge_base",
    }
]


def file_sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def pdf_metadata(path: Path) -> dict[str, Any]:
    if not path.exists() or PdfReader is None:
        return {"text_available": False, "page_count": None}
    try:
        reader = PdfReader(str(path))
        text = "".join((page.extract_text() or "")[:200] for page in reader.pages[:3])
        return {"text_available": bool(text.strip()), "page_count": len(reader.pages)}
    except Exception:
        return {"text_available": False, "page_count": None}


def enrich_document(record: dict[str, Any], fetched_at: str | None = None) -> dict[str, Any]:
    enriched = dict(record)
    local_path = record.get("local_path")
    absolute_path = PROJECT_ROOT / local_path if local_path else None
    metadata = pdf_metadata(absolute_path) if absolute_path else {"text_available": False, "page_count": None}
    enriched.update(
        {
            "sha256": file_sha256(absolute_path) if absolute_path else None,
            "fetched_at": fetched_at,
            "text_available": metadata["text_available"],
            "page_count": metadata["page_count"],
            "is_canonical": record["acquisition_status"] == "found" and bool(record.get("official_url")),
        }
    )
    return enriched


def numeric_rights_extraction_status(document: dict[str, Any]) -> dict[str, Any]:
    return {
        "plan_number": document["plan_number"],
        "document_id": document.get("document_id"),
        "numeric_rights_extracted": False,
        "exact_section": None,
        "confidence": 0.0,
        "status": "blocked" if document["acquisition_status"] != "found" else "not_extracted",
        "missing_requirement": (
            document.get("missing_requirement")
            or "Official PDF is cached but has no text layer; exact page/section/table requires OCR or manual review."
        ),
    }


def haifa_229_harvest(fetched_at: str | None = None) -> dict[str, Any]:
    fetched = fetched_at or datetime.now(timezone.utc).isoformat()
    documents = [enrich_document(record, fetched) for record in HAIFA_229_DOCUMENTS]
    supporting = [enrich_document(record, fetched) for record in SUPPORTING_DOCUMENTS]
    return {
        "family": "haifa_229",
        "documents": documents,
        "supporting_documents": supporting,
        "relations": list(HAIFA_229_RELATIONS),
        "rights_corpus_occurrences": list(HAIFA_229_RIGHTS_CORPUS_OCCURRENCES),
        "rights_matrix_candidates": list(HAIFA_229_RIGHTS_MATRIX_CANDIDATES),
        "review_queue": list(CANONICAL_REVIEW_QUEUE),
        "targeted_ocr": {
            "status": "blocked",
            "reason": "Cached official PDFs are scanned and no OCR engine is available in the local runtime.",
            "recommended_scope": [
                "חפ/229/ה/1 regulation pages 1-2",
                "חפ/922 regulation pages containing lots/areas table",
                "304-0153056 pages mentioning חפ/229ה, חפ/229י/5, and related calculation provisions",
            ],
        },
        "numeric_rights": [numeric_rights_extraction_status(document) for document in documents],
        "notes": "Commercial mirrors are used only for discovery and never as canonical rights sources.",
    }
