from app.scoring import ScoreInput, opportunity_score, confidence_score

def test_low_exact_match_lowers_confidence():
    base = dict(
        urban_renewal=80, planning=70, market_gap=70, timing=70, liquidity=70, risk=50,
        source_authority=90, recency=90, geographic_match=90,
        corroboration=80, completeness=80, conflict_penalty=0
    )
    a = ScoreInput(**base, exact_entity_match=95)
    b = ScoreInput(**base, exact_entity_match=25)
    assert confidence_score(a) > confidence_score(b)

def test_opportunity_is_separate_from_confidence():
    x = ScoreInput(
        urban_renewal=95, planning=90, market_gap=90, timing=90, liquidity=80, risk=55,
        source_authority=30, recency=30, geographic_match=30, exact_entity_match=30,
        corroboration=20, completeness=20, conflict_penalty=10
    )
    assert opportunity_score(x) > confidence_score(x)
