"""Selling-platform fee schedules.

The defaults below are the US rates for most categories without a store,
checked January 2027. Marketplaces change their
fees often and vary them by category, so check each platform's current fee
page and override these in your config file (see config.example.toml).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class FeeSchedule:
    name: str
    percent: float  # fraction of the sale price, e.g. 0.13 for 13%
    fixed: float = 0.0  # flat fee per order
    min_fee: float = 0.0

    def fee_for(self, sale_price: float) -> float:
        if sale_price <= 0:
            return 0.0
        fee = Decimal(str(sale_price)) * Decimal(str(self.percent)) + Decimal(str(self.fixed))
        fee = max(fee, Decimal(str(self.min_fee)))
        return float(fee.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


DEFAULT_FEES: dict[str, FeeSchedule] = {
    "ebay": FeeSchedule("ebay", percent=0.136, fixed=0.40),
    "mercari": FeeSchedule("mercari", percent=0.10),
    "poshmark": FeeSchedule("poshmark", percent=0.20, min_fee=2.95),
    "depop": FeeSchedule("depop", percent=0.033, fixed=0.45),  # payment processing only
    "whatnot": FeeSchedule("whatnot", percent=0.109, fixed=0.30),  # 8% + 2.9% processing
    "tiktok": FeeSchedule("tiktok", percent=0.06),
    "amazon": FeeSchedule("amazon", percent=0.15, fixed=0.99, min_fee=1.29),  # individual plan
    "facebook": FeeSchedule("facebook", percent=0.0),  # local pickup
    "local": FeeSchedule("local", percent=0.0),
}


def build_fee_table(overrides: dict | None = None) -> dict[str, FeeSchedule]:
    """Merge config overrides on top of the defaults."""
    table = dict(DEFAULT_FEES)
    for name, spec in (overrides or {}).items():
        base = table.get(name, FeeSchedule(name, 0.0))
        table[name] = FeeSchedule(
            name=name,
            percent=float(spec.get("percent", base.percent)),
            fixed=float(spec.get("fixed", base.fixed)),
            min_fee=float(spec.get("min_fee", base.min_fee)),
        )
    return table


def get_fee_schedule(platform: str, table: dict[str, FeeSchedule] | None = None) -> FeeSchedule:
    table = table or DEFAULT_FEES
    try:
        return table[platform.lower()]
    except KeyError as exc:
        known = ", ".join(sorted(table))
        raise ValueError(f"Unknown platform '{platform}'. Known: {known}") from exc
