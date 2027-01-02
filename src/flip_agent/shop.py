"""Flip shop: a self-contained web page for planning bulk buys to resell.

Reads a CSV of packs you could buy and writes one HTML file with profit per
unit, a cart and a budget. Required columns: name, lot_price, units. See COLUMNS
for the optional ones. An item is only suggested once it has both links: url
(the product page, at lot_price) and sell_url (a sale that supports sell_price).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

from .config import Settings
from .fees import FeeSchedule

DATA = Path(__file__).parent / "data"
REQUIRED = ("name", "lot_price", "units")
COLUMNS = ("name", "source", "lot_price", "units", "inbound_shipping", "weight_oz", "sell_price",
           "sell_through", "platform", "risk", "url", "sell_url", "sell_url_price", "buyer_shipping",
           "checked", "note", "image", "product_id", "orders", "rating")

# Override any of these under [shop] in flip-agent.toml.
SHOP_DEFAULTS = {
    "budget": 100.0,
    "max_share_per_item": 0.4,  # most of the budget one item can take
    "packaging_cost_per_unit": 0.35,
    "unsold_salvage_rate": 0.3,  # share of cost recovered on unsold units
    "min_net_per_unit": 3.0,  # below this an item is flagged "Thin margin"
    "outbound_shipping_by_oz": [[4, 4.75], [8, 5.5], [16, 7.25], [32, 9.5], [9999, 13.0]],
}
ROW_DEFAULTS = {"source": "Unknown", "weight_oz": "8", "sell_through": "0.5", "platform": "ebay"}

# Page key -> (fee table key, whether you pay the postage)
PLATFORMS = {
    "ebay": ("ebay", True),
    "mercari": ("mercari", True),
    "poshmark": ("poshmark", False),
    "depop": ("depop", True),
    "whatnot": ("whatnot", False),
    "tiktok": ("tiktok", True),
    "amazon": ("amazon", True),
    "fb_local": ("facebook", False),
    "fb_shipped": ("fb_shipped", True),
    "offerup": ("local", False),
}
FB_SHIPPED = FeeSchedule("fb_shipped", percent=0.10, min_fee=0.80)


def read_items(path: str | Path | None = None) -> list[dict]:
    path = Path(path) if path else DATA / "shop_sample.csv"
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        reader.fieldnames = [(h or "").strip().lower() for h in reader.fieldnames or []]
        missing = [c for c in REQUIRED if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"{path} is missing column(s): {', '.join(missing)}")
        rows = [{c: (row.get(c) or "").strip() for c in COLUMNS} for row in reader]
    rows = [r for r in rows if r["name"]]
    for r in rows:
        for col, low in (("lot_price", 0.0), ("units", 1.0)):
            try:
                ok = float(r[col]) >= low
            except ValueError:
                ok = False
            if not ok:
                raise ValueError(f"{r['name']}: {col} must be a number of at least {low:g}")
        for col, default in ROW_DEFAULTS.items():
            r[col] = r[col] or default
    return rows


def shop_config(settings: Settings, budget: float | None = None) -> dict:
    unknown = set(settings.shop) - set(SHOP_DEFAULTS)
    if unknown:
        raise ValueError(f"Unknown [shop] setting(s): {', '.join(sorted(unknown))}")
    cfg = {**SHOP_DEFAULTS, **settings.shop}
    if budget is not None:
        cfg["budget"] = budget
    cfg["platforms"] = {}
    for key, (fee_name, pays) in PLATFORMS.items():
        fs = settings.fees.get(fee_name, FB_SHIPPED)
        cfg["platforms"][key] = {"pct": fs.percent, "fixed": fs.fixed, "min_fee": fs.min_fee,
                                 "seller_pays_ship": pays}
    sites = json.loads((DATA / "sites.json").read_text(encoding="utf-8"))
    cfg["sites"] = {"buy": sites["buy"], "sell": sites["sell"]}
    return cfg


def render_shop(items: list[dict], cfg: dict) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(items)
    text = out.getvalue()
    # The page saves its cart under this key, so new items or settings start fresh.
    key = hashlib.sha256((json.dumps(cfg, sort_keys=True) + text).encode("utf-8")).hexdigest()[:12]

    def embed(value) -> str:  # "<" is escaped so data can't close the script tag
        return json.dumps(value).replace("<", "\\u003c")

    before, rest = (DATA / "shop_template.html").read_text(encoding="utf-8").split("__CONFIG__")
    middle, after = rest.split("__ITEMS__")
    return before + embed({**cfg, "key": key}) + middle + embed(text) + after
