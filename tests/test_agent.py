from flip_agent.agent import evaluate, max_buy_price, scan
from flip_agent.config import Settings
from flip_agent.models import Comp, Listing

COMPS = [Comp("Vitamix 5200 Blender", p) for p in (180, 185, 190, 195, 200)]


def _listing(price, **kw):
    return Listing(id="1", title="Vitamix 5200 Blender", category="home", price=price, source="t", **kw)


def test_profit_math():
    ev = evaluate(_listing(50), COMPS, Settings())
    # 190 - (190*0.1325 + 0.40 = 25.575 -> 25.58) - 10 shipping - 50 cost
    assert ev.estimate.value == 190
    assert ev.sale_fees == 25.58
    assert ev.profit == 104.42
    assert ev.decision == "BUY"


def test_thin_margin_passes():
    assert evaluate(_listing(150), COMPS, Settings()).decision == "PASS"


def test_watch_band():
    ev = evaluate(_listing(120), COMPS, Settings())
    assert ev.decision == "WATCH", ev.reasons


def test_local_sale_has_no_fees_or_shipping():
    ev = evaluate(_listing(50), COMPS, Settings(), platform="facebook")
    assert ev.sale_fees == 0 and ev.shipping_out == 0 and ev.profit == 140


def test_no_comps_is_pass():
    ev = evaluate(Listing(id="2", title="Mystery box", category="x", price=5, source="t"), COMPS)
    assert ev.decision == "PASS" and ev.score == 0


def test_low_confidence_buy_downgraded():
    ev = evaluate(_listing(20), COMPS[:2], Settings())
    assert ev.decision == "WATCH"


def test_max_buy_price_hits_targets():
    s = Settings()
    ceiling = max_buy_price(_listing(0), COMPS, s)
    ev = evaluate(_listing(ceiling), COMPS, s)
    assert ev.profit >= s.min_profit - 0.01
    assert ev.roi >= s.min_roi - 0.001
    assert evaluate(_listing(ceiling + 5), COMPS, s).decision != "BUY"


def test_scan_sorts_buys_first():
    results = scan([_listing(150), _listing(40)], COMPS)
    assert [r.decision for r in results][0] == "BUY"
