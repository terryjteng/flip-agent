"""Evaluate listings on every selling platform and build the dashboard's JSON."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone

from . import __version__
from .agent import evaluate, max_buy_price
from .config import Settings
from .models import Comp, Listing
from .pricing import match_comps

PLATFORMS = ("ebay", "mercari", "poshmark", "facebook")
_ORDER = {"BUY": 0, "WATCH": 1, "PASS": 2}


def build_report(
    pairs: list[tuple[Listing, list[Comp]]],
    settings: Settings,
    *,
    source: str,
    query: str = "",
    images: dict[str, dict] | None = None,
    notes: list[str] | None = None,
) -> dict:
    """``pairs`` is each listing with the comps to price it against."""
    images = images or {}
    results = {}
    for platform in PLATFORMS:
        rows = []
        for listing, comps in pairs:
            ev = evaluate(listing, comps, settings, platform)
            d = ev.to_dict()
            d["max_buy"] = max_buy_price(listing, comps, settings, platform)
            d["comps"] = [asdict(c) for c in match_comps(listing, comps, settings.min_similarity, settings.max_comp_age_days)]
            d["image"] = images.get(listing.id) or (
                {"url": listing.image_url, "source": "listing"} if listing.image_url else None
            )
            rows.append(d)
        rows.sort(key=lambda r: (_ORDER[r["decision"]], -r["score"]))
        results[platform] = rows

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version": __version__,
        "source": source,
        "query": query,
        "default_platform": settings.sell_platform,
        "targets": {
            "min_profit": settings.min_profit,
            "min_roi": settings.min_roi,
            "watch_roi": settings.watch_roi,
        },
        "notes": notes or [],
        "results": results,
    }
