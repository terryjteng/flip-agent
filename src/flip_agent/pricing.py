"""Estimate resale value from comparable sold items ("comps")."""

from __future__ import annotations

import re
import statistics

from .models import Comp, Listing, PriceEstimate

_STOPWORDS = {
    "a", "an", "and", "the", "for", "with", "of", "in", "on", "new", "used",
    "lot", "great", "condition", "works", "working", "tested", "good", "nice",
}
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) > 1}


# Words that describe the copy for sale, or are listing filler, rather than the product.
_LISTING_NOISE = {
    "sealed", "nib", "nwt", "nwob", "mens", "womens", "men", "women", "size", "free", "shipping",
    "fast", "hot", "sale", "2024", "2025", "2026", "authentic", "genuine", "original", "brand",
    "pcs", "pc", "set", "pack", "lot", "bundle", "wholesale",
}


def search_terms(title: str, max_words: int = 7) -> str:
    """A short search query for a listing title: its first few product words,
    keeping model numbers and dropping filler ("Free Shipping", "NWT", sizes)."""
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'.+-]*", title)
    keep = [w for w in words if w.lower() not in _LISTING_NOISE and w.lower() not in _STOPWORDS and len(w) > 1]
    return " ".join((keep or words)[:max_words])


def similarity(a: str, b: str) -> float:
    """Jaccard similarity of title tokens, 0..1."""
    ta, tb = tokenize(a), tokenize(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def match_comps(
    listing: Listing,
    comps: list[Comp],
    min_similarity: float = 0.35,
    max_age_days: int = 90,
) -> list[Comp]:
    """Return comps that describe the same item as the listing.

    An exact ``match_key`` on both sides wins; otherwise fall back to title
    similarity. Comps older than ``max_age_days`` are dropped. If any matches
    share the listing's condition, only those are kept.
    """
    fresh = [c for c in comps if c.days_ago <= max_age_days]
    if listing.match_key:
        matched = [c for c in fresh if c.match_key and c.match_key == listing.match_key]
    else:
        matched = [c for c in fresh if similarity(listing.title, c.title) >= min_similarity]

    same_condition = [c for c in matched if c.condition == listing.condition]
    return same_condition or matched


def _trim_outliers(prices: list[float]) -> list[float]:
    """Drop values outside 1.5x the interquartile range (needs 4+ values)."""
    if len(prices) < 4:
        return prices
    q = statistics.quantiles(prices, n=4)
    q1, q3 = q[0], q[2]
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    kept = [p for p in prices if lo <= p <= hi]
    return kept or prices


_DOWNGRADE = {"high": "medium", "medium": "low", "low": "low"}


def estimate_price(comps: list[Comp]) -> PriceEstimate:
    """Median of trimmed sold prices, with a 25th-75th percentile range.

    Sold comps win when there are any. With only asking prices (current
    listings), the estimate is the 25th percentile instead of the median,
    since asking prices run above what things sell for and a quick sale means
    undercutting, and confidence drops a level.
    """
    if not comps:
        return PriceEstimate(0.0, 0.0, 0.0, 0, "none")

    sold = [c for c in comps if c.kind == "sold"]
    basis = "sold" if sold else "asking"
    prices = sorted(_trim_outliers([c.sold_price for c in (sold or comps)]))
    if len(prices) >= 2:
        q = statistics.quantiles(prices, n=4, method="inclusive")
        low, high = q[0], q[2]
    else:
        low = high = prices[0]
    value = statistics.median(prices) if basis == "sold" else low

    n = len(prices)
    spread = (high - low) / value if value else 1.0
    if n >= 5 and spread <= 0.35:
        confidence = "high"
    elif n >= 3:
        confidence = "medium"
    else:
        confidence = "low"
    if basis == "asking":
        confidence = _DOWNGRADE[confidence]

    return PriceEstimate(round(value, 2), round(low, 2), round(high, 2), n, confidence, basis)
