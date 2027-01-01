"""Settings, loaded from an optional TOML file."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .fees import FeeSchedule, build_fee_table

DEFAULT_CONFIG_NAMES = ("flip-agent.toml", ".flip-agent.toml")


@dataclass
class Settings:
    sell_platform: str = "ebay"
    min_profit: float = 20.0  # dollars
    min_roi: float = 0.30  # 30%
    watch_roi: float = 0.15  # below min_roi but above this -> WATCH
    default_shipping_out: float = 10.0  # outbound shipping you pay per sale
    min_similarity: float = 0.35
    max_comp_age_days: int = 90
    db_path: str = "flip-agent.db"
    shipping_by_category: dict[str, float] = field(default_factory=dict)
    fees: dict[str, FeeSchedule] = field(default_factory=build_fee_table)
    shop: dict = field(default_factory=dict)  # see shop.SHOP_DEFAULTS

    def shipping_for(self, category: str) -> float:
        return float(self.shipping_by_category.get(category, self.default_shipping_out))


def load_settings(path: str | Path | None = None) -> Settings:
    """Load settings from ``path``, or from a default file in the current
    directory if one exists; otherwise return defaults."""
    candidate: Path | None = None
    if path:
        candidate = Path(path)
        if not candidate.exists():
            raise FileNotFoundError(f"Config file not found: {candidate}")
    else:
        for name in DEFAULT_CONFIG_NAMES:
            if Path(name).exists():
                candidate = Path(name)
                break

    if candidate is None:
        return Settings()

    with candidate.open("rb") as fh:
        raw = tomllib.load(fh)

    agent = raw.get("agent", {})
    s = Settings()
    for key in (
        "sell_platform", "min_profit", "min_roi", "watch_roi", "default_shipping_out",
        "min_similarity", "max_comp_age_days", "db_path",
    ):
        if key in agent:
            setattr(s, key, type(getattr(s, key))(agent[key]))
    s.shipping_by_category = {k: float(v) for k, v in raw.get("shipping", {}).items()}
    s.fees = build_fee_table(raw.get("fees"))
    s.shop = dict(raw.get("shop", {}))
    return s
