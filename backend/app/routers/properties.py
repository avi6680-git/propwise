from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.address_resolver import AddressResolutionError, resolve_israel_address
from app.scoring import ScoreInput, opportunity_score, confidence_score

router = APIRouter(tags=["properties"])


class AddressResolveRequest(BaseModel):
    address: str

DEMO = {
    "ha-kibbutzim-27-haifa": {
        "address": "הקיבוצים 27, חיפה",
        "opportunity_inputs": dict(
            urban_renewal=92, planning=68, market_gap=85, timing=72, liquidity=74, risk=55,
            source_authority=86, recency=88, geographic_match=92, exact_entity_match=78,
            corroboration=82, completeness=66, conflict_penalty=3
        ),
        "missing_evidence": [
            "הסכם פינוי-בינוי / נספח תמורה",
            "שטח רשום ומוכר לצורך התמורה",
            "אחוז חתימות מאומת",
            "מספר תוכנית וסטטוס סטטוטורי מדויק"
        ]
    },
    "dagania-10-haifa": {
        "address": "דגניה 10, חיפה",
        "opportunity_inputs": dict(
            urban_renewal=90, planning=72, market_gap=78, timing=74, liquidity=75, risk=50,
            source_authority=88, recency=87, geographic_match=95, exact_entity_match=90,
            corroboration=82, completeness=72, conflict_penalty=1
        ),
        "missing_evidence": ["מסמכי התמורה לדירה הספציפית", "אימות מלא של מצב ההיתר/התוכנית"]
    },
    "dafna-10-kiryat-bialik": {
        "address": "דפנה 10, קריית ביאליק",
        "opportunity_inputs": dict(
            urban_renewal=55, planning=58, market_gap=62, timing=45, liquidity=65, risk=64,
            source_authority=72, recency=78, geographic_match=60, exact_entity_match=45,
            corroboration=52, completeness=46, conflict_penalty=8
        ),
        "missing_evidence": ["אימות שהכתובת נמצאת בפוליגון התחדשות ספציפי"]
    }
}

@router.get("/properties/{slug}/analysis")
def property_analysis(slug: str):
    data = DEMO.get(slug)
    if not data:
        raise HTTPException(404, "Property demo case not found")
    x = ScoreInput(**data["opportunity_inputs"])
    return {
        "address": data["address"],
        "opportunity_score": opportunity_score(x),
        "confidence_score": confidence_score(x),
        "risk_score": x.risk,
        "missing_evidence": data["missing_evidence"],
        "model_version": "mvp-0.3"
    }

@router.post("/score")
def score(payload: dict):
    x = ScoreInput(**payload)
    return {
        "opportunity_score": opportunity_score(x),
        "confidence_score": confidence_score(x)
    }


@router.post("/address/resolve")
def resolve_address(payload: AddressResolveRequest):
    try:
        return resolve_israel_address(payload.address)
    except AddressResolutionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
