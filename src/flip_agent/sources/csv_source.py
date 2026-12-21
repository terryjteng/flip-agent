"""Load listings and comps from your own CSV files.

listings CSV columns: id,title,category,price,source,condition,shipping_in,url,location,match_key,image_url
comps CSV columns:    title,sold_price,condition,platform,days_ago,match_key
Only id/title/price (listings) and title/sold_price (comps) are required.
"""

from __future__ import annotations

import csv
from pathlib import Path

from ..models import Comp, Listing
from .base import Source


def _read(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(fh)]


class CsvSource(Source):
    name = "csv"

    def __init__(self, listings_path: str | None = None, comps_path: str | None = None):
        self.listings_path = listings_path
        self.comps_path = comps_path

    def listings(self, query: str | None = None, category: str | None = None) -> list[Listing]:
        if not self.listings_path:
            raise ValueError("CSV source needs --listings <file.csv>")
        rows = _read(self.listings_path)
        items = [Listing.from_dict({**r, "source": r.get("source") or "csv"}) for r in rows]
        return self._filter(items, query, category)

    def comps(self, query: str | None = None) -> list[Comp]:
        if not self.comps_path:
            raise ValueError("CSV source needs --comps <file.csv>")
        rows = _read(self.comps_path)
        return [Comp.from_dict({**r, "days_ago": r.get("days_ago") or 0}) for r in rows]
