"""Command-line interface: `flip-agent <command>`."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .agent import evaluate, max_buy_price, scan
from .config import load_settings
from .fees import get_fee_schedule
from .inventory import STATUSES, Inventory
from .live import BUY_SOURCES, find_listings, live_settings, price_listings
from .models import Listing
from .pricing import search_terms
from .shop import read_items, render_shop, shop_config
from .sources import SOURCES, get_source


def _money(x: float | None) -> str:
    if x is None:
        return "-"
    return f"-${abs(x):,.2f}" if x < 0 else f"${x:,.2f}"


def _source_from_args(args) -> object:
    if args.source == "csv":
        return get_source("csv", listings_path=args.listings, comps_path=args.comps)
    return get_source(args.source)


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) if rows else len(h) for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(w) for h, w in zip(headers, widths))
    print(line)
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(str(c).ljust(w) for c, w in zip(r, widths)))


# ---- commands -------------------------------------------------------------

def _live_scan(args, settings):
    BUY_SOURCES[args.source]()._require_keys()
    if not args.query:
        raise ValueError(f"--source {args.source} needs a search, e.g. -q 'phone case'")
    listings, notes = find_listings(args.query, [args.source], max_price=args.max_price)
    if not listings:
        raise RuntimeError("; ".join(notes) or "No listings found.")
    pairs, more = price_listings(listings)
    for note in notes + more:
        print(f"note: {note}", file=sys.stderr)
    s = live_settings(settings)
    results = [evaluate(l, comps, s, args.platform) for l, comps in pairs]
    order = {"BUY": 0, "WATCH": 1, "PASS": 2}
    results.sort(key=lambda e: (order[e.decision], -e.score))
    if args.category:
        results = [r for r in results if r.listing.category == args.category]
    return results


def cmd_scan(args, settings) -> int:
    if args.source in BUY_SOURCES:
        results = _live_scan(args, settings)
    else:
        src = _source_from_args(args)
        listings = src.listings(query=args.query, category=args.category)
        comps = src.comps(query=args.query)
        results = scan(listings, comps, settings, args.platform)
    if args.only:
        results = [r for r in results if r.decision == args.only.upper()]
    if args.limit:
        results = results[: args.limit]

    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
        return 0
    if not results:
        print("No listings matched.")
        return 0

    rows = [
        [r.decision, f"{r.score:.0f}", r.listing.title[:42], _money(r.listing.total_cost)]
        + (
            [_money(r.estimate.value), _money(r.profit), f"{r.roi:.0%}"]
            if r.estimate.comp_count else ["-", "-", "-"]
        )
        + [r.estimate.confidence]
        for r in results
    ]
    _print_table(["DECISION", "SCORE", "ITEM", "COST", "RESALE", "PROFIT", "ROI", "CONF"], rows)
    buys = sum(1 for r in results if r.decision == "BUY")
    print(f"\n{len(results)} listings, {buys} BUY. Selling on {results[0].platform}.")
    return 0


def cmd_evaluate(args, settings) -> int:
    src = _source_from_args(args)
    listing = Listing(
        id="manual", title=args.title, category=args.category, price=args.price,
        source="manual", condition=args.condition, shipping_in=args.shipping_in,
        match_key=args.match_key or "",
    )
    if args.source == "ebay":
        comps = src.comps(query=search_terms(args.title))
        settings = live_settings(settings)
    else:
        comps = src.comps(query=args.title)
    ev = evaluate(listing, comps, settings, args.platform)
    ceiling = max_buy_price(listing, comps, settings, args.platform)

    if args.json:
        out = ev.to_dict()
        out["max_buy_price"] = ceiling
        print(json.dumps(out, indent=2))
        return 0

    print(f"{ev.decision}  (score {ev.score:.0f}/100)  {listing.title}")
    print(f"  Your cost        {_money(listing.total_cost)}")
    print(f"  Est. resale      {_money(ev.estimate.value)}  on {ev.platform}")
    print(f"  Sale fees        {_money(-ev.sale_fees)}")
    print(f"  Shipping out     {_money(-ev.shipping_out)}")
    print(f"  Profit           {_money(ev.profit)}  ({ev.roi:.0%} ROI)")
    print(f"  Max to pay       {_money(ceiling)}  to hit your targets")
    for reason in ev.reasons:
        print(f"  - {reason}")
    return 0


def cmd_fees(args, settings) -> int:
    rows = []
    for name in sorted(settings.fees):
        fs = get_fee_schedule(name, settings.fees)
        fee = fs.fee_for(args.price)
        rows.append([name, f"{fs.percent:.2%} + {_money(fs.fixed)}", _money(fee), _money(args.price - fee)])
    _print_table(["PLATFORM", "FEE RULE", "FEE", "YOU KEEP"], rows)
    print("\nFee defaults are approximate; set current rates in flip-agent.toml.")
    return 0


def cmd_shop(args, settings) -> int:
    items = read_items(args.items)
    out = Path(args.out)
    out.write_text(render_shop(items, shop_config(settings, args.budget)), encoding="utf-8")
    print(f"Wrote {out} with {len(items)} items. Open it in your browser.")
    if args.open:
        webbrowser.open(out.resolve().as_uri())
    return 0


def cmd_inv(args, settings) -> int:
    db = args.db or settings.db_path
    with Inventory(db) as inv:
        if args.inv_cmd == "add":
            item = inv.add(args.title, args.cost, args.category, args.source or "", args.date, args.notes or "")
            print(f"Added #{item.id}: {item.title} ({_money(item.cost)})")
        elif args.inv_cmd == "list":
            items = inv.list(args.status)
            if not items:
                print("Inventory is empty.")
                return 0
            rows = [[i.id, i.status, i.title[:40], _money(i.cost), _money(i.list_price),
                     _money(i.sold_price), _money(i.profit), i.days_held if i.days_held is not None else "-"]
                    for i in items]
            _print_table(["ID", "STATUS", "ITEM", "COST", "LISTED", "SOLD", "PROFIT", "DAYS"], rows)
        elif args.inv_cmd == "list-item":
            item = inv.mark_listed(args.id, args.price, args.platform)
            print(f"#{item.id} listed on {item.platform} at {_money(item.list_price)}")
        elif args.inv_cmd == "sell":
            fees = args.fees
            if fees is None:
                item = inv.get(args.id)
                platform = args.platform or item.platform or settings.sell_platform
                fees = get_fee_schedule(platform, settings.fees).fee_for(args.price)
            item = inv.mark_sold(args.id, args.price, fees, args.shipping, args.platform)
            print(f"#{item.id} sold for {_money(item.sold_price)}; profit {_money(item.profit)}")
        elif args.inv_cmd == "delete":
            inv.delete(args.id)
            print(f"Deleted #{args.id}")
        elif args.inv_cmd == "report":
            r = inv.report()
            if args.json:
                print(json.dumps(r, indent=2))
                return 0
            print(f"Items: {r['items_total']} total, {r['items_sold']} sold, {r['items_in_stock']} in stock")
            print(f"Capital tied up in stock: {_money(r['capital_in_stock'])}")
            print(f"Revenue: {_money(r['revenue'])}   Profit: {_money(r['profit'])}   ROI on sold: {r['roi_on_sold']:.0%}")
            avg = r["avg_days_to_sell"]
            print(f"Avg days to sell: {avg if avg is not None else '-'}")
    return 0


# ---- parser ---------------------------------------------------------------

def _add_source_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--source", choices=sorted(SOURCES), default="sample", help="where listings/comps come from")
    p.add_argument("--listings", help="listings CSV (with --source csv)")
    p.add_argument("--comps", help="sold comps CSV (with --source csv)")
    p.add_argument("--platform", help="platform you'll sell on (default from config)")
    p.add_argument("--json", action="store_true", help="output JSON")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="flip-agent", description="Find and track profitable resale flips.")
    p.add_argument("--version", action="version", version=f"flip-agent {__version__}")
    p.add_argument("--config", help="path to a flip-agent.toml config file")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="evaluate every listing from a source and rank them")
    _add_source_args(s)
    s.add_argument("-q", "--query", help="search text (live sources) or title filter (sample/csv)")
    s.add_argument("--max-price", type=float, help="most to pay per item (live sources)")
    s.add_argument("-c", "--category", help="only this category")
    s.add_argument("--only", choices=["buy", "watch", "pass"], help="show one decision type")
    s.add_argument("-n", "--limit", type=int, help="max rows")
    s.set_defaults(func=cmd_scan)

    e = sub.add_parser("evaluate", help="evaluate one item you found")
    _add_source_args(e)
    e.add_argument("title")
    e.add_argument("price", type=float)
    e.add_argument("--category", default="general")
    e.add_argument("--condition", default="used")
    e.add_argument("--shipping-in", type=float, default=0.0, help="what you pay to get it")
    e.add_argument("--match-key", help="exact model number to match comps on")
    e.set_defaults(func=cmd_evaluate)

    f = sub.add_parser("fees", help="compare platform fees at a sale price")
    f.add_argument("price", type=float)
    f.set_defaults(func=cmd_fees)

    sh = sub.add_parser("shop", help="build the Flip shop page for planning bulk buys")
    sh.add_argument("--items", help="CSV of packs to consider (default: made-up samples)")
    sh.add_argument("--budget", type=float, help="starting budget (default from config)")
    sh.add_argument("-o", "--out", default="flip-shop.html", help="file to write")
    sh.add_argument("--open", action="store_true", help="open the page in your browser")
    sh.set_defaults(func=cmd_shop)

    inv = sub.add_parser("inv", help="track inventory")
    inv.add_argument("--db", help="SQLite file (default from config)")
    isub = inv.add_subparsers(dest="inv_cmd", required=True)

    a = isub.add_parser("add", help="record a purchase")
    a.add_argument("title")
    a.add_argument("cost", type=float)
    a.add_argument("--category", default="general")
    a.add_argument("--source")
    a.add_argument("--date", help="YYYY-MM-DD (default today)")
    a.add_argument("--notes")

    l = isub.add_parser("list", help="show inventory")
    l.add_argument("--status", choices=STATUSES)

    li = isub.add_parser("list-item", help="mark an item as listed for sale")
    li.add_argument("id", type=int)
    li.add_argument("price", type=float)
    li.add_argument("--platform", default="ebay")

    so = isub.add_parser("sell", help="mark an item sold")
    so.add_argument("id", type=int)
    so.add_argument("price", type=float)
    so.add_argument("--fees", type=float, help="actual fees (default: calculated)")
    so.add_argument("--shipping", type=float, default=0.0, help="shipping you paid")
    so.add_argument("--platform")

    d = isub.add_parser("delete", help="remove an item")
    d.add_argument("id", type=int)

    r = isub.add_parser("report", help="profit summary")
    r.add_argument("--json", action="store_true")

    inv.set_defaults(func=cmd_inv)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        settings = load_settings(args.config)
        return args.func(args, settings)
    except (ValueError, KeyError, FileNotFoundError, RuntimeError, NotImplementedError) as exc:
        msg = exc.args[0] if isinstance(exc, KeyError) and exc.args else exc
        print(f"error: {msg}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
