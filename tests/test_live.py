import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from flip_agent import live, web
from flip_agent.models import Comp, Listing
from flip_agent.pricing import estimate_price, search_terms
from flip_agent.sources import aliexpress, ebay
from flip_agent.sources.http import SourceError

EBAY_ITEM = {
    "itemId": "v1|123|0",
    "title": "Magnetic Phone Case for iPhone 15 Pro Max Clear",
    "price": {"value": "4.99", "currency": "USD"},
    "shippingOptions": [{"shippingCost": {"value": "1.50"}}, {"shippingCost": {"value": "3.00"}}],
    "itemWebUrl": "https://www.ebay.com/itm/123",
    "image": {"imageUrl": "https://i.ebayimg.com/123.jpg"},
    "condition": "New",
    "itemLocation": {"city": "Austin", "stateOrProvince": "TX"},
    "categories": [{"categoryName": "Cell Phones & Accessories"}],
    "seller": {"username": "caseshop"},
}


def _asking(n, price):
    return {**EBAY_ITEM, "itemId": f"v1|{n}|0", "itemWebUrl": f"https://www.ebay.com/itm/{n}",
            "price": {"value": str(price)}, "shippingOptions": [{"shippingCost": {"value": "0"}}]}


@pytest.fixture
def fake_ebay(monkeypatch):
    """Route eBay API calls to canned responses; record what was sent."""
    calls = []
    state = {"insights": False}

    def fake(url, *, params=None, data=None, headers=None, timeout=20):
        calls.append({"url": url, "params": params, "data": data})
        if url == ebay.TOKEN_URL:
            if data["scope"] == ebay.INSIGHTS_SCOPE and not state["insights"]:
                raise SourceError("HTTP 400: invalid_scope")
            return {"access_token": f"tok-{data['scope'][-8:]}", "expires_in": 7200}
        if url == ebay.SOLD_URL:
            return {"itemSales": [{"title": "Magnetic Phone Case iPhone 15 Pro Max", "lastSoldPrice": {"value": "14.00"},
                                   "lastSoldDate": "2026-12-01T10:00:00.000Z", "condition": "New",
                                   "itemWebUrl": "https://www.ebay.com/itm/sold1"}] * 5}
        if url == ebay.SEARCH_URL:
            if params.get("sort") == "price":
                return {"itemSummaries": [EBAY_ITEM]}
            return {"itemSummaries": [EBAY_ITEM] + [_asking(n, p) for n, p in enumerate((12, 13, 14, 15, 16), 200)]}
        raise AssertionError(url)

    monkeypatch.setattr(ebay, "request_json", fake)
    monkeypatch.setattr(ebay, "_token_cache", {})
    monkeypatch.setenv("EBAY_CLIENT_ID", "id")
    monkeypatch.setenv("EBAY_CLIENT_SECRET", "secret")
    return calls, state


def test_ebay_listings_parse_real_fields(fake_ebay):
    calls, _ = fake_ebay
    [l] = ebay.EbaySource().listings("iphone 15 case", max_price=10, condition="new")
    assert (l.price, l.shipping_in, l.url, l.image_url) == (4.99, 1.5, "https://www.ebay.com/itm/123", "https://i.ebayimg.com/123.jpg")
    assert l.id == "ebay:v1|123|0" and l.condition == "new" and l.category == "electronics"
    search = next(c for c in calls if c["url"] == ebay.SEARCH_URL)
    assert search["params"]["sort"] == "price"
    assert "price:[..10]" in search["params"]["filter"] and "conditions:{NEW}" in search["params"]["filter"]


def test_ebay_comps_fall_back_to_asking_prices(fake_ebay):
    src = ebay.EbaySource()
    comps = src.comps_for("phone case", exclude_url=EBAY_ITEM["itemWebUrl"])
    assert src._insights_ok is False
    assert [c.sold_price for c in comps] == [12, 13, 14, 15, 16]
    assert all(c.kind == "asking" and c.url for c in comps)


def test_ebay_comps_use_sold_prices_when_granted(fake_ebay):
    _, state = fake_ebay
    state["insights"] = True
    comps = ebay.EbaySource().comps_for("phone case")
    assert comps and all(c.kind == "sold" and c.sold_price == 14.0 and c.days_ago >= 0 for c in comps)


def test_asking_price_estimate_is_conservative():
    sold = estimate_price([Comp("x", p) for p in (10, 12, 14, 16, 18)])
    asking = estimate_price([Comp("x", p, kind="asking") for p in (10, 12, 14, 16, 18)])
    assert sold.basis == "sold" and sold.value == 14
    assert asking.basis == "asking" and asking.value == asking.low < 14
    assert asking.confidence == "medium" and sold.confidence == "high"


def test_aliexpress_parses_products_and_retries_md5(monkeypatch):
    sent = []

    def fake(url, *, data=None, **kw):
        sent.append(data)
        if data["sign_method"] == "sha256":
            return {"error_response": {"code": "IncompleteSignature", "msg": "The request signature does not conform"}}
        assert data["sign"] == aliexpress.sign({k: v for k, v in data.items() if k != "sign"}, "s3cret", "md5")
        return {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": 200, "result": {
            "products": {"product": [{
                "product_id": 1005001, "product_title": "Silicone Kitchen Utensil Set 12pcs",
                "target_sale_price": "6.80", "product_detail_url": "https://www.aliexpress.us/item/1005001.html",
                "product_main_image_url": "https://ae01.alicdn.com/1.jpg", "lastest_volume": 2400,
                "first_level_category_name": "Home & Garden"}]}}}}}

    monkeypatch.setattr(aliexpress, "request_json", fake)
    monkeypatch.setattr(aliexpress.AliExpressSource, "_sign_method", "sha256")
    src = aliexpress.AliExpressSource("key", "s3cret", "track")
    [l] = src.listings("utensil set", max_price=8)
    assert (l.price, l.url, l.image_url, l.category, l.seller) == (
        6.8, "https://www.aliexpress.us/item/1005001.html", "https://ae01.alicdn.com/1.jpg", "home", "2400 orders")
    assert sent[-1]["max_sale_price"] == "800" and sent[-1]["tracking_id"] == "track"
    assert aliexpress.AliExpressSource._sign_method == "md5"


def test_aliexpress_needs_all_keys(monkeypatch):
    for k in ("ALIEXPRESS_APP_KEY", "ALIEXPRESS_APP_SECRET", "ALIEXPRESS_TRACKING_ID"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RuntimeError, match="ALIEXPRESS_TRACKING_ID"):
        aliexpress.AliExpressSource().listings("x")


def test_search_terms_drops_listing_filler():
    assert search_terms("2026 NEW Free Shipping Sony WH-1000XM4 Headphones NWT") == "Sony WH-1000XM4 Headphones"


def test_price_listings_without_ebay_keys_reports_it(monkeypatch):
    monkeypatch.delenv("EBAY_CLIENT_ID", raising=False)
    pairs, notes = live.price_listings([Listing("1", "Thing", "general", 5, "temu")])
    assert pairs[0][1] == [] and "EBAY_CLIENT_ID" in notes[0]


def test_live_scan_end_to_end(fake_ebay):
    report = web.scan({"q": "iphone 15 case", "sources": "ebay", "max_price": "10", "ship_out": "4", "min_profit": "3", "min_roi": "0.5"})
    [row] = report["results"]["ebay"]
    assert row["listing"]["url"] == EBAY_ITEM["itemWebUrl"]
    assert row["image"]["source"] == "listing"
    assert row["estimate"]["basis"] == "asking" and row["comps"]
    assert all(c["url"] != EBAY_ITEM["itemWebUrl"] for c in row["comps"])  # never its own comp
    assert row["shipping_out"] == 4 and report["source"] == "live"


def test_evaluate_items_validates_and_prices(fake_ebay):
    with pytest.raises(web.BadRequest, match="price"):
        web.evaluate_items({"items": [{"title": "Phone case"}]})
    report = web.evaluate_items({"items": [{"title": "Magnetic Phone Case iPhone 15 Pro Max", "price": "1.20",
                                            "quantity": 50, "url": "https://www.temu.com/x.html", "source": "Temu"}],
                                 "ship_out": 4})
    [row] = report["results"]["ebay"]
    assert row["listing"]["quantity"] == 50 and row["listing"]["source"] == "temu"
    assert row["estimate"]["comp_count"] >= 3


def test_hosted_shop_page():
    html = web.shop_page()
    assert "<h1>Flip shop</h1>" in html and "__CONFIG__" not in html


def test_http_handler_routes():
    server = ThreadingHTTPServer(("127.0.0.1", 0), web.ApiHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        status = json.load(urllib.request.urlopen(f"{base}/api/status"))
        assert set(status["sources"]) == {"ebay", "aliexpress"}
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(f"{base}/api/scan")
        assert exc.value.code == 400 and "search" in json.load(exc.value)["error"]
    finally:
        server.shutdown()
