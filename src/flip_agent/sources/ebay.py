"""eBay source (stub).

This is where a live eBay integration plugs in. It is intentionally not
implemented yet: you'll need your own eBay developer keys, and the APIs that
return sold-item data have their own access rules.

To implement:
  1. Create an app at https://developer.ebay.com and get a client ID/secret.
  2. Put them in environment variables EBAY_CLIENT_ID / EBAY_CLIENT_SECRET
     (never commit them; .env is already in .gitignore).
  3. Use the Browse API's item_summary/search endpoint for active listings and
     map each result to ``Listing`` (its image.imageUrl goes in ``image_url``).
  4. For comps, use whatever sold-data access your account has and map each
     result to ``Comp``.
"""

from __future__ import annotations

import os

from ..models import Comp, Listing
from .base import Source


class EbaySource(Source):
    name = "ebay"

    def __init__(self, client_id: str | None = None, client_secret: str | None = None):
        self.client_id = client_id or os.environ.get("EBAY_CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("EBAY_CLIENT_SECRET")

    def _require_keys(self) -> None:
        if not (self.client_id and self.client_secret):
            raise RuntimeError(
                "eBay source needs EBAY_CLIENT_ID and EBAY_CLIENT_SECRET environment variables."
            )

    def listings(self, query: str | None = None, category: str | None = None) -> list[Listing]:
        self._require_keys()
        raise NotImplementedError("eBay listings are not implemented yet; see sources/ebay.py.")

    def comps(self, query: str | None = None) -> list[Comp]:
        self._require_keys()
        raise NotImplementedError("eBay comps are not implemented yet; see sources/ebay.py.")
