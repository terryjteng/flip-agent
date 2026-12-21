"""Core data types shared across the package."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Listing:
    """An item currently for sale that we might buy."""

    id: str
    title: str
    category: str
    price: float
    source: str
    condition: str = "used"
    shipping_in: float = 0.0
    url: str = ""
    location: str = ""
    match_key: str = ""  # optional exact key (e.g. a model number) for comp matching
    image_url: str = ""
    quantity: int = 1  # units in the lot or minimum order; price is per unit
    seller: str = ""

    @property
    def total_cost(self) -> float:
        return round(self.price + self.shipping_in, 2)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Listing":
        return cls(
            id=str(d["id"]),
            title=d["title"],
            category=d.get("category", "general"),
            price=float(d["price"]),
            source=d.get("source", "unknown"),
            condition=d.get("condition", "used"),
            shipping_in=float(d.get("shipping_in", 0) or 0),
            url=d.get("url", ""),
            location=d.get("location", ""),
            match_key=d.get("match_key", ""),
            image_url=d.get("image_url", ""),
            quantity=max(1, int(float(d.get("quantity") or 1))),
            seller=d.get("seller", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Comp:
    """A comparable sold item used to estimate resale value."""

    title: str
    sold_price: float
    condition: str = "used"
    platform: str = "ebay"
    days_ago: int = 0
    match_key: str = ""
    kind: str = "sold"  # "sold", or "asking" for a current listing's price
    url: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Comp":
        return cls(
            title=d["title"],
            sold_price=float(d["sold_price"]),
            condition=d.get("condition", "used"),
            platform=d.get("platform", "ebay"),
            days_ago=int(d.get("days_ago", 0)),
            match_key=d.get("match_key", ""),
            kind=d.get("kind", "sold"),
            url=d.get("url", ""),
        )


@dataclass
class PriceEstimate:
    value: float
    low: float
    high: float
    comp_count: int
    confidence: str  # "high" | "medium" | "low" | "none"
    basis: str = "sold"  # "sold" prices, or "asking" prices of current listings


@dataclass
class Evaluation:
    """The result of running a listing through the agent."""

    listing: Listing
    estimate: PriceEstimate
    platform: str
    sale_fees: float
    shipping_out: float
    net_proceeds: float
    profit: float
    roi: float
    score: float
    decision: str  # "BUY" | "WATCH" | "PASS"
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["listing"] = self.listing.to_dict()
        return d
