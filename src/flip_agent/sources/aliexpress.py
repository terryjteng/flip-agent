"""AliExpress source: wholesale-priced products from the official Affiliate API.

Setup:
  1. Join the AliExpress Portals affiliate program (https://portals.aliexpress.com),
     then create an app on the Open Platform (https://openservice.aliexpress.com)
     for the Affiliate API. Approval can take a few days.
  2. Set ALIEXPRESS_APP_KEY, ALIEXPRESS_APP_SECRET and ALIEXPRESS_TRACKING_ID
     (the tracking ID is in Portals under Account > Tracking ID; without it the
     API returns no products).

Uses ``aliexpress.affiliate.product.query``. Each product comes with its real
sale price, direct product link, photo and recent order count. The API does
not return shipping cost, so ``shipping_in`` is ALIEXPRESS_SHIPPING (default
0, since most items ship free); check the price at checkout.

Signing: requests are signed with HMAC-SHA256 (sorted key+value pairs, keyed
with the app secret). If the gateway rejects that signature, the client
retries once with the older MD5 scheme (secret + pairs + secret) and keeps
whichever works.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time

from ..models import Listing
from .base import Source
from .http import SourceError, request_json

GATEWAY = "https://api-sg.aliexpress.com/sync"
METHOD = "aliexpress.affiliate.product.query"
SORTS = {"price": "SALE_PRICE_ASC", "orders": "LAST_VOLUME_DESC"}

_CATEGORY_HINTS = {
    "phone": "electronics", "electronic": "electronics", "computer": "electronics",
    "consumer": "electronics", "clothing": "clothing", "apparel": "clothing",
    "home": "home", "kitchen": "home", "toy": "toys", "jewelry": "accessories",
    "beauty": "beauty", "watch": "accessories",
}


def sign(params: dict, secret: str, method: str = "sha256") -> str:
    pairs = "".join(f"{k}{params[k]}" for k in sorted(params))
    if method == "md5":
        return hashlib.md5(f"{secret}{pairs}{secret}".encode("utf-8")).hexdigest().upper()
    return hmac.new(secret.encode("utf-8"), pairs.encode("utf-8"), hashlib.sha256).hexdigest().upper()


def _find(obj, key: str):
    """Depth-first search for ``key`` in nested dicts (the response wrapping
    differs between gateway versions)."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            found = _find(v, key)
            if found is not None:
                return found
    return None


def _price(p: dict) -> float:
    for key in ("target_sale_price", "target_app_sale_price", "sale_price", "app_sale_price"):
        try:
            value = float(p.get(key) or 0)
        except (TypeError, ValueError):
            continue
        if value > 0:
            return value
    return 0.0


def _category(p: dict) -> str:
    name = (p.get("first_level_category_name") or "").lower()
    return next((v for k, v in _CATEGORY_HINTS.items() if k in name), "general")


class AliExpressSource(Source):
    name = "aliexpress"
    _sign_method = "sha256"  # shared across instances once a retry finds what works

    def __init__(self, app_key: str | None = None, app_secret: str | None = None,
                 tracking_id: str | None = None, shipping_in: float | None = None):
        self.app_key = app_key or os.environ.get("ALIEXPRESS_APP_KEY")
        self.app_secret = app_secret or os.environ.get("ALIEXPRESS_APP_SECRET")
        self.tracking_id = tracking_id or os.environ.get("ALIEXPRESS_TRACKING_ID")
        env_ship = os.environ.get("ALIEXPRESS_SHIPPING")
        self.shipping_in = shipping_in if shipping_in is not None else float(env_ship or 0)

    def _require_keys(self) -> None:
        missing = [n for n, v in (("ALIEXPRESS_APP_KEY", self.app_key), ("ALIEXPRESS_APP_SECRET", self.app_secret),
                                  ("ALIEXPRESS_TRACKING_ID", self.tracking_id)) if not v]
        if missing:
            raise RuntimeError(f"AliExpress source needs {', '.join(missing)} environment variables.")

    def _call(self, business: dict) -> dict:
        self._require_keys()
        tried = []
        for method in dict.fromkeys([AliExpressSource._sign_method, "md5", "sha256"]):
            params = {
                "app_key": self.app_key,
                "method": METHOD,
                "timestamp": str(int(time.time() * 1000)),
                "sign_method": method,
                "format": "json",
                "v": "2.0",
                **{k: str(v) for k, v in business.items() if v not in (None, "")},
            }
            params["sign"] = sign(params, self.app_secret, method)
            resp = request_json(GATEWAY, data=params)
            err = resp.get("error_response")
            if err and "sign" in f"{err.get('code', '')} {err.get('msg', '')} {err.get('sub_code', '')}".lower():
                tried.append(method)
                continue
            AliExpressSource._sign_method = method
            return resp
        raise SourceError(f"AliExpress rejected the request signature (tried {', '.join(tried)}). Check the app secret.")

    def listings(self, query: str | None = None, category: str | None = None, *,
                 max_price: float | None = None, sort: str = "orders", limit: int = 40) -> list[Listing]:
        self._require_keys()
        if not query:
            raise ValueError("AliExpress listings need a search query")
        resp = self._call({
            "keywords": query,
            "page_no": 1,
            "page_size": min(limit, 50),
            "sort": SORTS.get(sort, sort),
            "max_sale_price": int(round(max_price * 100)) if max_price else None,  # in cents
            "target_currency": "USD",
            "target_language": "EN",
            "ship_to_country": "US",
            "tracking_id": self.tracking_id,
        })
        err = resp.get("error_response")
        if err:
            raise SourceError(f"AliExpress: {err.get('sub_msg') or err.get('msg') or err}")
        code = _find(resp, "resp_code")
        if code not in (None, 200, "200"):
            raise SourceError(f"AliExpress: {_find(resp, 'resp_msg') or f'error {code}'}")

        products = _find(resp, "product") or []
        if isinstance(products, dict):
            products = [products]
        out = []
        for p in products:
            price = _price(p)
            if price <= 0:
                continue
            orders = p.get("lastest_volume") or p.get("latest_volume") or 0
            out.append(Listing(
                id=f"aliexpress:{p.get('product_id')}",
                title=p.get("product_title", ""),
                category=_category(p),
                price=price,
                source="aliexpress",
                condition="new",
                shipping_in=self.shipping_in,
                url=p.get("product_detail_url") or p.get("promotion_link") or "",
                location="ships from China",
                image_url=p.get("product_main_image_url", ""),
                seller=f"{orders} orders" if orders else "",
            ))
        return self._filter(out, None, category)

    def comps(self, query: str | None = None):
        raise NotImplementedError("AliExpress is a buy-side source; resale prices come from eBay.")
