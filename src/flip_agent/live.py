"""Live scans: find real listings on buy-side sources, then price each one
against its own eBay resale search.

A failing source never sinks the whole scan; its error goes into ``notes``
so the dashboard can say which source needs attention.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from .config import Settings
from .models import Comp, Listing
from .pricing import search_terms
from .sources.aliexpress import AliExpressSource
from .sources.ebay import EbaySource
from .sources.http import SourceError

BUY_SOURCES = {"ebay": EbaySource, "aliexpress": AliExpressSource}

# Live comps come from an eBay search for the listing's own title, so they are
# already relevant; titles from different sites word things differently, so
# the similarity bar is lower than for the bundled sample data.
LIVE_MIN_SIMILARITY = 0.2

_SOURCE_ERRORS = (SourceError, RuntimeError, ValueError, KeyError)


def live_settings(settings: Settings) -> Settings:
    return replace(settings, min_similarity=min(settings.min_similarity, LIVE_MIN_SIMILARITY))


def find_listings(
    query: str,
    sources: list[str],
    *,
    max_price: float | None = None,
    condition: str | None = None,
    limit: int = 30,
) -> tuple[list[Listing], list[str]]:
    notes: list[str] = []

    def run(name: str) -> list[Listing]:
        src = BUY_SOURCES[name]()
        kwargs = {"max_price": max_price, "limit": limit}
        if name == "ebay":
            kwargs["condition"] = condition
        return src.listings(query, **kwargs)

    names = [n for n in sources if n in BUY_SOURCES]
    unknown = [n for n in sources if n not in BUY_SOURCES]
    if unknown:
        notes.append(f"Unknown source(s): {', '.join(unknown)}")
    listings: list[Listing] = []
    with ThreadPoolExecutor(max_workers=max(1, len(names))) as pool:
        futures = {n: pool.submit(run, n) for n in names}
        for name, fut in futures.items():
            try:
                found = fut.result()
                listings.extend(found)
                if not found:
                    notes.append(f"{name}: no listings found for '{query}'")
            except _SOURCE_ERRORS as exc:
                notes.append(f"{name}: {exc}")
    return listings, notes


def price_listings(
    listings: list[Listing],
    *,
    ebay: EbaySource | None = None,
    workers: int = 8,
) -> tuple[list[tuple[Listing, list[Comp]]], list[str]]:
    """Pair every listing with eBay resale comps for its title."""
    ebay = ebay or EbaySource()
    notes: list[str] = []
    try:
        ebay._require_keys()
    except RuntimeError as exc:
        return [(l, []) for l in listings], [f"Resale prices: {exc}"]

    queries = {l.id: search_terms(l.title) for l in listings}
    cache: dict[str, list[Comp]] = {}

    def fetch(q: str) -> tuple[str, list[Comp] | str]:
        try:
            return q, ebay.comps_for(q)
        except _SOURCE_ERRORS as exc:
            return q, str(exc)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for q, result in pool.map(fetch, sorted(set(queries.values()))):
            if isinstance(result, str):
                notes.append(f"Resale prices for '{q}': {result}")
                cache[q] = []
            else:
                cache[q] = result

    if ebay._insights_ok is False:
        notes.append("eBay sold-price data isn't enabled for these keys, so resale estimates use current asking prices.")
    pairs = [
        (l, [c for c in cache[queries[l.id]] if not (l.url and c.url == l.url)])
        for l in listings
    ]
    return pairs, notes
