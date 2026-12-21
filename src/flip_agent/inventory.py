"""SQLite-backed inventory: what you bought, what's listed, what sold."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

STATUSES = ("bought", "listed", "sold")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    category      TEXT NOT NULL DEFAULT 'general',
    cost          REAL NOT NULL,
    bought_on     TEXT NOT NULL,
    source        TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'bought',
    list_price    REAL,
    platform      TEXT,
    listed_on     TEXT,
    sold_price    REAL,
    fees          REAL,
    shipping_out  REAL,
    sold_on       TEXT,
    notes         TEXT NOT NULL DEFAULT ''
);
"""


@dataclass
class Item:
    id: int
    title: str
    category: str
    cost: float
    bought_on: str
    source: str
    status: str
    list_price: float | None
    platform: str | None
    listed_on: str | None
    sold_price: float | None
    fees: float | None
    shipping_out: float | None
    sold_on: str | None
    notes: str

    @property
    def profit(self) -> float | None:
        if self.status != "sold" or self.sold_price is None:
            return None
        return round(self.sold_price - (self.fees or 0) - (self.shipping_out or 0) - self.cost, 2)

    @property
    def days_held(self) -> int | None:
        end = self.sold_on or date.today().isoformat()
        try:
            return (date.fromisoformat(end) - date.fromisoformat(self.bought_on)).days
        except ValueError:
            return None


class Inventory:
    def __init__(self, path: str | Path = "flip-agent.db"):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Inventory":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _row(self, row: sqlite3.Row) -> Item:
        return Item(**dict(row))

    def add(self, title: str, cost: float, category: str = "general", source: str = "",
            bought_on: str | None = None, notes: str = "") -> Item:
        cur = self.conn.execute(
            "INSERT INTO items (title, category, cost, bought_on, source, notes) VALUES (?,?,?,?,?,?)",
            (title, category, float(cost), bought_on or date.today().isoformat(), source, notes),
        )
        self.conn.commit()
        return self.get(cur.lastrowid)

    def get(self, item_id: int) -> Item:
        row = self.conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise KeyError(f"No item with id {item_id}")
        return self._row(row)

    def list(self, status: str | None = None) -> list[Item]:
        if status:
            if status not in STATUSES:
                raise ValueError(f"status must be one of {STATUSES}")
            rows = self.conn.execute("SELECT * FROM items WHERE status = ? ORDER BY id", (status,))
        else:
            rows = self.conn.execute("SELECT * FROM items ORDER BY id")
        return [self._row(r) for r in rows]

    def mark_listed(self, item_id: int, list_price: float, platform: str, listed_on: str | None = None) -> Item:
        item = self.get(item_id)
        if item.status == "sold":
            raise ValueError(f"Item {item_id} is already sold")
        self.conn.execute(
            "UPDATE items SET status='listed', list_price=?, platform=?, listed_on=? WHERE id=?",
            (float(list_price), platform, listed_on or date.today().isoformat(), item_id),
        )
        self.conn.commit()
        return self.get(item_id)

    def mark_sold(self, item_id: int, sold_price: float, fees: float = 0.0, shipping_out: float = 0.0,
                  platform: str | None = None, sold_on: str | None = None) -> Item:
        item = self.get(item_id)
        if item.status == "sold":
            raise ValueError(f"Item {item_id} is already sold")
        self.conn.execute(
            "UPDATE items SET status='sold', sold_price=?, fees=?, shipping_out=?, "
            "platform=COALESCE(?, platform), sold_on=? WHERE id=?",
            (float(sold_price), float(fees), float(shipping_out), platform,
             sold_on or date.today().isoformat(), item_id),
        )
        self.conn.commit()
        return self.get(item_id)

    def delete(self, item_id: int) -> None:
        self.get(item_id)
        self.conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        self.conn.commit()

    def report(self) -> dict:
        items = self.list()
        sold = [i for i in items if i.status == "sold"]
        unsold = [i for i in items if i.status != "sold"]
        revenue = sum(i.sold_price or 0 for i in sold)
        cost_sold = sum(i.cost for i in sold)
        profit = sum(i.profit or 0 for i in sold)
        held = [i.days_held for i in sold if i.days_held is not None]
        return {
            "items_total": len(items),
            "items_sold": len(sold),
            "items_in_stock": len(unsold),
            "capital_in_stock": round(sum(i.cost for i in unsold), 2),
            "revenue": round(revenue, 2),
            "profit": round(profit, 2),
            "roi_on_sold": round(profit / cost_sold, 4) if cost_sold else 0.0,
            "avg_days_to_sell": round(sum(held) / len(held), 1) if held else None,
        }
