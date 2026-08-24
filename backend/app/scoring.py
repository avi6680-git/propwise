from dataclasses import dataclass

@dataclass
class ScoreInput:
    urban_renewal: float
    planning: float
    market_gap: float
    timing: float
    liquidity: float
    risk: float
    source_authority: float
    recency: float
    geographic_match: float
    exact_entity_match: float
    corroboration: float
    completeness: float
    conflict_penalty: float = 0.0

def clamp(v: float) -> float:
    return max(0.0, min(100.0, v))

def opportunity_score(x: ScoreInput) -> float:
    raw = (
        x.urban_renewal * 0.30 +
        x.planning * 0.20 +
        x.market_gap * 0.25 +
        x.timing * 0.15 +
        x.liquidity * 0.10
    )
    # Risk is explicit and modest in MVP. UI must also show it separately.
    adjusted = raw - max(0, x.risk - 50) * 0.12
    return round(clamp(adjusted), 1)

def confidence_score(x: ScoreInput) -> float:
    raw = (
        x.source_authority * 0.25 +
        x.recency * 0.15 +
        x.geographic_match * 0.20 +
        x.exact_entity_match * 0.20 +
        x.corroboration * 0.10 +
        x.completeness * 0.10
    )
    return round(clamp(raw - x.conflict_penalty), 1)
