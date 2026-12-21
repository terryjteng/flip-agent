"""Bundled sample data so the agent runs with zero setup."""

from __future__ import annotations

import json
from importlib import resources

from ..models import Comp, Listing
from .base import Source


def _load(name: str) -> list[dict]:
    text = resources.files("flip_agent").joinpath("data", name).read_text(encoding="utf-8")
    return json.loads(text)


class SampleSource(Source):
    name = "sample"

    def listings(self, query: str | None = None, category: str | None = None) -> list[Listing]:
        items = [Listing.from_dict(d) for d in _load("sample_listings.json")]
        return self._filter(items, query, category)

    def comps(self, query: str | None = None) -> list[Comp]:
        return [Comp.from_dict(d) for d in _load("sample_comps.json")]
