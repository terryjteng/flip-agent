"""eBay source: real listings and resale prices from eBay's official APIs.

Setup:
  1. Create a free account at https://developer.ebay.com, then create a
     Production keyset (Application Keys page) to get a Client ID and Secret.
  2. Set EBAY_CLIENT_ID and EBAY_CLIENT_SECRET as environment variables
     (never commit them; .env is in .gitignore).

What it uses:
  * Browse API ``item_summary/search`` for active listings. ``listings()``
    returns the cheapest Buy It Now items for a search, with each item's
    real price, shipping, photo and direct link.
  * For resale prices, ``comps_for()`` tries the Marketplace Insights API
    (sold items). eBay only grants that API on request, so without it the
    comps are current asking prices and the estimate is discounted
    accordingly (see pricing.estimate_price).
"""

from __future__ import annotations

import base64
import os
import time
from datetime import datetime, timezone

from ..models import Comp, Listing
from .base import Source
from .http import SourceError, request_json

API = "https://api.ebay.com"
TOKEN_URL = f"{API}/identity/v1/oauth2/token"
SEARCH_URL = f"{API}/buy/browse/v1/item_summary/search"
SOLD_URL = f"{API}/buy/marketplace_insights/v1_beta/item_sales/search"
BROWSE_SCOPE = "https://api.ebay.com/oauth/api_scope"
INSIGHTS_SCOPE = "https://api.ebay.com/oauth/api_scope/buy.marketplace.insights"

# eBay top-level category names -> flip-agent categories (used for shipping costs).
_CATEGORY_HINTS = {
    "cell phones": "electronics", "computers": "electronics", "consumer electronics": "electronics",
    "video games": "electronics", "cameras": "electronics", "clothing": "clothing",
    "home": "home", "toys": "toys", "collectibles": "toys", "jewelry": "accessories",
}

_token_cache: dict[tuple[str, str], tuple[str, float]] = {}


def _category(item: dict) -> str:
    for cat in item.get("categories") or []:
        name = (cat.get("categoryName") or "").lower()
        for hint, mapped in _CATEGORY_HINTS.items():
            if hint in name:
                return mapped
    return "general"


def _money(obj: dict | None) -> float:
    try:
        return float((obj or {}).get("value") or 0)
    except (TypeError, ValueError):
        return 0.0


def _shipping(item: dict) -> float:
    options = item.get("shippingOptions") or []
    costs = [_money(o.get("shippingCost")) for o in options if o.get("shippingCost")]
    return min(costs) if costs else 0.0


def _condition(item: dict) -> str:
    return "new" if (item.get("condition") or "").lower().startswith("new") else "used"


def _days_ago(iso: str | None) -> int:
    if not iso:
        return 0
    try:
        sold = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return max(0, (datetime.now(timezone.utc) - sold).days)
    except ValueError:
        return 0


class EbaySource(Source):
    name = "ebay"

    def __init__(self, client_id: str | None = None, client_secret: str | None = None,
                 marketplace: str = "EBAY_US"):
        self.client_id = client_id or os.environ.get("EBAY_CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("EBAY_CLIENT_SECRET")
        self.marketplace = marketplace
        self._insights_ok: bool | None = None  # unknown until first try

    def _require_keys(self) -> None:
        if not (self.client_id and self.client_secret):
            raise RuntimeError(
                "eBay source needs EBAY_CLIENT_ID and EBAY_CLIENT_SECRET environment variables."
            )

    def _token(self, scope: str = BROWSE_SCOPE) -> str:
        self._require_keys()
        key = (self.client_id, scope)
        cached = _token_cache.get(key)
        if cached and cached[1] > time.time() + 60:
            return cached[0]
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        resp = request_json(
            TOKEN_URL,
            data={"grant_type": "client_credentials", "scope": scope},
            headers={"Authorization": f"Basic {basic}"},
        )
        token = resp["access_token"]
        _token_cache[key] = (token, time.time() + float(resp.get("expires_in", 7200)))
        return token

    def _get(self, url: str, params: dict, scope: str = BROWSE_SCOPE) -> dict:
        return request_json(
            url,
            params=params,
            headers={
                "Authorization": f"Bearer {self._token(scope)}",
                "X-EBAY-C-MARKETPLACE-ID": self.marketplace,
                "Accept": "application/json",
            },
        )

    # ---- active listings ----------------------------------------------------

    def search(self, query: str, *, max_price: float | None = None, min_price: float | None = None,
               condition: str | None = None, sort: str | None = None, limit: int = 50) -> list[dict]:
        filters = ["buyingOptions:{FIXED_PRICE}", "priceCurrency:USD", "itemLocationCountry:US"]
        if max_price or min_price:
            filters.append(f"price:[{min_price or ''}..{max_price or ''}]")
        if condition in ("new", "used"):
            filters.append("conditions:{NEW}" if condition == "new" else "conditions:{USED}")
        params = {"q": query, "limit": min(limit, 200), "filter": ",".join(filters)}
        if sort:
            params["sort"] = sort
        return self._get(SEARCH_URL, params).get("itemSummaries") or []

    def listings(self, query: str | None = None, category: str | None = None, *,
                 max_price: float | None = None, condition: str | None = None,
                 limit: int = 40) -> list[Listing]:
        """The cheapest Buy It Now listings for ``query``."""
        self._require_keys()
        if not query:
            raise ValueError("eBay listings need a search query")
        items = self.search(query, max_price=max_price, condition=condition, sort="price", limit=limit)
        out = []
        for it in items:
            price = _money(it.get("price"))
            if price <= 0:
                continue
            loc = it.get("itemLocation") or {}
            out.append(Listing(
                id=f"ebay:{it.get('itemId')}",
                title=it.get("title", ""),
                category=_category(it),
                price=price,
                source="ebay",
                condition=_condition(it),
                shipping_in=_shipping(it),
                url=it.get("itemWebUrl", ""),
                location=", ".join(x for x in (loc.get("city"), loc.get("stateOrProvince"), loc.get("postalCode")) if x),
                image_url=(it.get("image") or {}).get("imageUrl", ""),
                seller=(it.get("seller") or {}).get("username", ""),
            ))
        return self._filter(out, None, category)

    # ---- resale prices --------------------------------------------------------

    def _sold(self, query: str, limit: int) -> list[Comp]:
        data = self._get(SOLD_URL, {"q": query, "limit": min(limit, 200)}, scope=INSIGHTS_SCOPE)
        comps = []
        for it in data.get("itemSales") or []:
            price = _money(it.get("lastSoldPrice"))
            if price > 0:
                comps.append(Comp(
                    title=it.get("title", ""),
                    sold_price=price,
                    condition=_condition(it),
                    platform="ebay",
                    days_ago=_days_ago(it.get("lastSoldDate")),
                    kind="sold",
                    url=it.get("itemWebUrl", ""),
                ))
        return comps

    def comps_for(self, query: str, *, exclude_url: str = "", condition: str | None = None,
                  limit: int = 40) -> list[Comp]:
        """Resale prices for items like ``query``: sold prices when this
        account has Marketplace Insights access, otherwise asking prices
        (item price + shipping) of current Buy It Now listings."""
        if self._insights_ok is not False:
            try:
                sold = self._sold(query, limit)
                self._insights_ok = True
                if sold:
                    return sold
            except SourceError:
                self._insights_ok = False  # not granted for this keyset; stop asking
        comps = []
        for it in self.search(query, condition=condition, limit=limit):
            url = it.get("itemWebUrl", "")
            if exclude_url and url == exclude_url:
                continue
            price = _money(it.get("price"))
            if price > 0:
                comps.append(Comp(
                    title=it.get("title", ""),
                    sold_price=round(price + _shipping(it), 2),
                    condition=_condition(it),
                    platform="ebay",
                    kind="asking",
                    url=url,
                ))
        return comps

    def comps(self, query: str | None = None) -> list[Comp]:
        self._require_keys()
        if not query:
            raise ValueError("eBay comps need a search query")
        return self.comps_for(query)
