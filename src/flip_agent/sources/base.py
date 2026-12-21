from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Comp, Listing


class Source(ABC):
    """A place that supplies active listings and sold comps."""

    name: str = "base"

    @abstractmethod
    def listings(self, query: str | None = None, category: str | None = None) -> list[Listing]:
        ...

    @abstractmethod
    def comps(self, query: str | None = None) -> list[Comp]:
        ...

    @staticmethod
    def _filter(listings: list[Listing], query: str | None, category: str | None) -> list[Listing]:
        out = listings
        if category:
            out = [l for l in out if l.category.lower() == category.lower()]
        if query:
            q = query.lower()
            out = [l for l in out if q in l.title.lower()]
        return out
