"""Export flip-agent scan results as JSON for the dashboard.

Usage (from the repo root):
    python dashboard/scripts/export_data.py                       # bundled sample data
    python dashboard/scripts/export_data.py --source csv --listings l.csv --comps c.csv
    python dashboard/scripts/export_data.py --config flip-agent.toml -o out.json

Writes dashboard/public/data/scan.json by default. The dashboard loads that file
on start, and can also open any file this script produces.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from flip_agent import __version__  # noqa: E402
from flip_agent.agent import max_buy_price, scan  # noqa: E402
from flip_agent.config import load_settings  # noqa: E402
from flip_agent.pricing import match_comps  # noqa: E402
from flip_agent.sources import SOURCES, get_source  # noqa: E402

PLATFORMS = ("ebay", "mercari", "poshmark", "facebook")
DEFAULT_OUT = REPO / "dashboard" / "public" / "data" / "scan.json"


def build(args) -> dict:
    settings = load_settings(args.config)
    if args.source == "csv":
        src = get_source("csv", listings_path=args.listings, comps_path=args.comps)
    else:
        src = get_source(args.source)
    listings = src.listings()
    comps = src.comps()

    results = {}
    for platform in PLATFORMS:
        rows = []
        for ev in scan(listings, comps, settings, platform):
            d = ev.to_dict()
            d["max_buy"] = max_buy_price(ev.listing, comps, settings, platform)
            d["comps"] = [
                c.__dict__ for c in match_comps(
                    ev.listing, comps, settings.min_similarity, settings.max_comp_age_days
                )
            ]
            rows.append(d)
        results[platform] = rows

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version": __version__,
        "source": args.source,
        "default_platform": settings.sell_platform,
        "targets": {
            "min_profit": settings.min_profit,
            "min_roi": settings.min_roi,
            "watch_roi": settings.watch_roi,
        },
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--config")
    p.add_argument("--source", choices=sorted(SOURCES), default="sample")
    p.add_argument("--listings")
    p.add_argument("--comps")
    p.add_argument("-o", "--out", default=str(DEFAULT_OUT))
    args = p.parse_args(argv)

    data = build(args)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    n = len(data["results"][data["default_platform"]])
    print(f"Wrote {n} listings x {len(PLATFORMS)} platforms to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
