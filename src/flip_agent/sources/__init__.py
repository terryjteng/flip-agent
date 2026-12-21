"""Pluggable data sources for listings and sold comps.

Add a new source by subclassing ``Source`` and registering it in ``SOURCES``.
"""

from __future__ import annotations

from .base import Source
from .csv_source import CsvSource
from .ebay import EbaySource
from .sample import SampleSource

SOURCES: dict[str, type[Source]] = {
    "sample": SampleSource,
    "csv": CsvSource,
    "ebay": EbaySource,
}


def get_source(name: str, **kwargs) -> Source:
    try:
        cls = SOURCES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown source '{name}'. Known: {', '.join(sorted(SOURCES))}") from exc
    return cls(**kwargs)


__all__ = ["Source", "SampleSource", "CsvSource", "EbaySource", "SOURCES", "get_source"]
