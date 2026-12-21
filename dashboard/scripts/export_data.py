"""Export flip-agent scan results as JSON for the dashboard.

Usage (from the repo root):
    python dashboard/scripts/export_data.py                       # bundled sample data
    python dashboard/scripts/export_data.py --source csv --listings l.csv --comps c.csv
    python dashboard/scripts/export_data.py --config flip-agent.toml -o out.json
    python dashboard/scripts/export_data.py --no-images           # skip the photo search

Listings without an image_url get a photo looked up by title (see images.py).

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
sys.path.insert(0, str(Path(__file__).resolve().parent))

from flip_agent.config import load_settings  # noqa: E402
from flip_agent.report import PLATFORMS, build_report  # noqa: E402
from flip_agent.sources import get_source  # noqa: E402
from images import lookup_images  # noqa: E402

DEFAULT_OUT = REPO / "dashboard" / "public" / "data" / "scan.json"


def build(args) -> dict:
    settings = load_settings(args.config)
    if args.source == "csv":
        src = get_source("csv", listings_path=args.listings, comps_path=args.comps)
    else:
        src = get_source(args.source)
    listings = src.listings()
    comps = src.comps()

    images = {}
    if args.images:
        need = [l.title for l in listings if not l.image_url]
        found = lookup_images(need, refresh=args.refresh_images) if need else {}
        images = {l.id: found[l.title] for l in listings if not l.image_url and found.get(l.title)}

    return build_report([(l, comps) for l in listings], settings, source=args.source, images=images)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--config")
    p.add_argument("--source", choices=["sample", "csv"], default="sample",
                   help="live sources are searched from the dashboard instead")
    p.add_argument("--listings")
    p.add_argument("--comps")
    p.add_argument("-o", "--out", default=str(DEFAULT_OUT))
    p.add_argument("--no-images", dest="images", action="store_false", help="don't look up item photos")
    p.add_argument("--refresh-images", action="store_true", help="search again instead of using the cache")
    args = p.parse_args(argv)

    data = build(args)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    rows = data["results"][data["default_platform"]]
    with_img = sum(1 for r in rows if r["image"])
    print(f"Wrote {len(rows)} listings x {len(PLATFORMS)} platforms ({with_img} with photos) to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
