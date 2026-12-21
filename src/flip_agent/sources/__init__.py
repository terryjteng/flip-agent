"""Pluggable data sources for listings and sold comps.

Add a new source by subclassing ``Source`` and registering it in ``SOURCES``.
"""

from __future__ import annotations

from .aliexpress import AliExpressSource
from .base import Source
from .csv_source import CsvSource
from .ebay import EbaySource
from .sample import SampleSource

SOURCES: dict[str, type[Source]] = {
    "sample": SampleSource,
    "csv": CsvSource,
    "ebay": EbaySource,
    "aliexpress": AliExpressSource,
}


def get_source(name: str, **kwargs) -> Source:
    try:
        cls = SOURCES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown source '{name}'. Known: {', '.join(sorted(SOURCES))}") from exc
    return cls(**kwargs)


__all__ = ["Source", "SampleSource", "CsvSource", "EbaySource", "AliExpressSource", "SOURCES", "get_source"]
