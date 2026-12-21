from flip_agent.models import Comp, Listing
from flip_agent.pricing import estimate_price, match_comps, similarity


def _listing(**kw):
    base = dict(id="1", title="Sony WH-1000XM4 Headphones", category="electronics", price=50, source="t")
    base.update(kw)
    return Listing(**base)


def test_similarity_ignores_filler_words():
    assert similarity("Sony WH-1000XM4 headphones great condition", "Sony WH-1000XM4 Headphones") == 1.0


def test_match_by_title_similarity():
    comps = [Comp("Sony WH-1000XM4 Wireless Headphones", 140), Comp("Bose QC45 Headphones", 150)]
    matched = match_comps(_listing(), comps)
    assert [c.title for c in matched] == ["Sony WH-1000XM4 Wireless Headphones"]


def test_match_key_beats_title():
    comps = [Comp("totally different words", 100, match_key="ABC"), Comp("Sony WH-1000XM4 Headphones", 140)]
    matched = match_comps(_listing(match_key="ABC"), comps)
    assert [c.sold_price for c in matched] == [100]


def test_old_comps_dropped():
    comps = [Comp("Sony WH-1000XM4 Headphones", 140, days_ago=200)]
    assert match_comps(_listing(), comps, max_age_days=90) == []


def test_prefers_same_condition():
    comps = [Comp("Sony WH-1000XM4 Headphones", 200, condition="new"), Comp("Sony WH-1000XM4 Headphones", 140)]
    matched = match_comps(_listing(condition="used"), comps)
    assert [c.sold_price for c in matched] == [140]


def test_estimate_trims_outliers_and_rates_confidence():
    comps = [Comp("x", p) for p in (100, 102, 98, 101, 99, 5)]
    est = estimate_price(comps)
    assert est.value == 100
    assert est.comp_count == 5
    assert est.confidence == "high"


def test_estimate_with_no_comps():
    est = estimate_price([])
    assert est.confidence == "none" and est.value == 0


def test_low_confidence_with_few_comps():
    assert estimate_price([Comp("x", 50), Comp("x", 60)]).confidence == "low"
