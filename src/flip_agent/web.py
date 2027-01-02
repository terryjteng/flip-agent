"""JSON API for the dashboard.

  GET  /api/status                 which sources have keys configured
  GET  /api/scan?q=...             live search: buy-side listings, each priced on eBay
       &sources=ebay,aliexpress    (default: both)
       &max_price=10               most to pay per unit
       &condition=new|used         eBay listings only
       &ship_out=4.5 &min_profit=5 &min_roi=0.5   targets (default: config)
  POST /api/evaluate               price items you found yourself (Temu links,
       {"items": [{title, price, url, quantity, shipping_in, image_url, source}],
        "ship_out": ..., "min_profit": ..., "min_roi": ...}
                                   wholesale CSV rows)
  GET  /shop (or /api/shop)        the Flip shop page (HTML)

``ApiHandler`` is a BaseHTTPRequestHandler, so the same class serves Vercel's
Python runtime (api/*.py) and the local dev server (dashboard/scripts/dev_api.py).
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from .config import Settings, load_settings
from .live import BUY_SOURCES, find_listings, live_settings, price_listings
from .models import Listing
from .report import build_report
from .shop import read_items, render_shop, shop_config

MAX_ITEMS = 60  # per evaluate request, to protect API quotas
MAX_LIMIT = 40  # listings per source per scan


class BadRequest(ValueError):
    pass


def _num(value, name: str, lo: float = 0, hi: float = 1e6) -> float | None:
    if value in (None, ""):
        return None
    try:
        x = float(value)
    except (TypeError, ValueError):
        raise BadRequest(f"{name} must be a number")
    if not lo <= x <= hi:
        raise BadRequest(f"{name} must be between {lo} and {hi}")
    return x


def _settings(opts: dict) -> Settings:
    s = live_settings(load_settings(os.environ.get("FLIP_AGENT_CONFIG")))
    ship = _num(opts.get("ship_out"), "ship_out", 0, 500)
    if ship is not None:
        s = replace(s, default_shipping_out=ship, shipping_by_category={})
    profit = _num(opts.get("min_profit"), "min_profit", 0, 10000)
    if profit is not None:
        s = replace(s, min_profit=profit)
    roi = _num(opts.get("min_roi"), "min_roi", 0, 100)
    if roi is not None:
        s = replace(s, min_roi=roi, watch_roi=min(s.watch_roi, roi / 2))
    return s


def status() -> dict:
    env = os.environ
    return {
        "sources": {
            "ebay": bool(env.get("EBAY_CLIENT_ID") and env.get("EBAY_CLIENT_SECRET")),
            "aliexpress": bool(env.get("ALIEXPRESS_APP_KEY") and env.get("ALIEXPRESS_APP_SECRET")
                               and env.get("ALIEXPRESS_TRACKING_ID")),
        },
    }


def scan(params: dict) -> dict:
    q = (params.get("q") or "").strip()
    if not q:
        raise BadRequest("Enter something to search for")
    if len(q) > 120:
        raise BadRequest("Search is too long")
    sources = [s.strip() for s in (params.get("sources") or ",".join(BUY_SOURCES)).split(",") if s.strip()]
    condition = params.get("condition") if params.get("condition") in ("new", "used") else None
    limit = int(_num(params.get("limit"), "limit", 1, MAX_LIMIT) or 30)
    settings = _settings(params)

    listings, notes = find_listings(
        q, sources, max_price=_num(params.get("max_price"), "max_price", 0, 100000),
        condition=condition, limit=limit,
    )
    pairs, more = price_listings(listings)
    return build_report(pairs, settings, source="live", query=q, notes=notes + more)


def evaluate_items(body: dict) -> dict:
    items = body.get("items")
    if not isinstance(items, list) or not items:
        raise BadRequest("Send items: a list of {title, price} objects")
    if len(items) > MAX_ITEMS:
        raise BadRequest(f"At most {MAX_ITEMS} items per request")
    listings = []
    for i, raw in enumerate(items):
        if not isinstance(raw, dict) or not str(raw.get("title", "")).strip():
            raise BadRequest(f"Item {i + 1} needs a title")
        price = _num(raw.get("price"), f"item {i + 1} price", 0.01, 100000)
        if price is None:
            raise BadRequest(f"Item {i + 1} needs a price")
        listings.append(Listing.from_dict({
            **{k: raw[k] for k in ("url", "image_url", "condition", "category", "seller", "location") if raw.get(k)},
            "id": f"import:{i + 1}",
            "title": str(raw["title"]).strip()[:300],
            "price": price,
            "source": str(raw.get("source") or "import").lower()[:40],
            "shipping_in": _num(raw.get("shipping_in"), f"item {i + 1} shipping", 0, 10000) or 0,
            "quantity": int(_num(raw.get("quantity"), f"item {i + 1} quantity", 1, 100000) or 1),
            "condition": raw.get("condition") or "new",
        }))
    settings = _settings(body)
    pairs, notes = price_listings(listings)
    return build_report(pairs, settings, source=body.get("source") or "import", notes=notes)


def shop_page() -> str:
    """Flip shop with the sample items; your own are pasted in and stay in the browser."""
    return render_shop(read_items(), shop_config(load_settings(os.environ.get("FLIP_AGENT_CONFIG"))))


class ApiHandler(BaseHTTPRequestHandler):
    def _send(self, status_code: int, payload: dict | str) -> None:
        html = isinstance(payload, str)
        body = (payload if html else json.dumps(payload)).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", f"{'text/html' if html else 'application/json'}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _route(self, method: str) -> None:
        url = urlparse(self.path)
        endpoint = url.path.rstrip("/").rsplit("/", 1)[-1]
        try:
            if method == "GET" and endpoint == "status":
                return self._send(200, status())
            if method == "GET" and endpoint == "shop":
                return self._send(200, shop_page())
            if method == "GET" and endpoint == "scan":
                params = {k: v[-1] for k, v in parse_qs(url.query).items()}
                return self._send(200, scan(params))
            if method == "POST" and endpoint == "evaluate":
                length = int(self.headers.get("Content-Length") or 0)
                if length > 1_000_000:
                    raise BadRequest("Request is too large")
                try:
                    body = json.loads(self.rfile.read(length) or b"{}")
                except ValueError:
                    raise BadRequest("Body must be JSON")
                return self._send(200, evaluate_items(body))
            return self._send(404, {"error": f"No {method} /api/{endpoint}"})
        except BadRequest as exc:
            return self._send(400, {"error": str(exc)})
        except Exception as exc:  # report, don't crash the function
            return self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_GET(self) -> None:
        self._route("GET")

    def do_POST(self) -> None:
        self._route("POST")

    def log_message(self, fmt, *args) -> None:  # keep test and dev output quiet
        if os.environ.get("FLIP_AGENT_LOG"):
            super().log_message(fmt, *args)
