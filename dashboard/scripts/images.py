"""Find a photo for a listing that has no image_url.

Searches Openverse (Flickr, Wikimedia and other openly licensed collections),
then Wikimedia Commons, and keeps only licenses that allow commercial use.
Each result keeps its license, author and source page for attribution.

A photo is only accepted when its title shares the listing's key words and
contains every model number in the listing title (75192, 245, 5200...), so an
item gets no image rather than the wrong one. Results, misses included, are
cached in image_cache.json next to this file; pass --refresh-images to the
export script to search again.
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from flip_agent.pricing import tokenize

CACHE_PATH = Path(__file__).with_name("image_cache.json")
UA = {"User-Agent": "flip-agent/0.1 (https://github.com/terryjteng/flip-agent)"}

# Words that describe the copy for sale rather than the product.
_NOISE = {
    "sealed", "nib", "nwt", "mens", "womens", "men", "women", "kids", "size",
    "white", "black", "grey", "gray", "console", "wireless", "generation",
    "2nd", "3rd", "1st", "vintage", "bundle", "xs", "s", "m", "l", "xl",
}
_SKIP = {"logo", "icon", "diagram", "screenshot", "outer"}
_TAG_RE = re.compile(r"<[^>]+>")


def _get(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return json.load(r)


def _plain(value: str) -> str:
    return html.unescape(_TAG_RE.sub("", value or "")).strip()


def _key_words(title: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9'/.-]+", title)
    keep = [w for w in words if w.lower().strip(".") not in _NOISE and tokenize(w)]
    return keep or words


def _queries(title: str) -> list[str]:
    words = _key_words(title)
    return list(dict.fromkeys(" ".join(words[:n]) for n in range(len(words), 1, -1))) or [title]


def _model_numbers(title: str) -> set[str]:
    """Tokens that name a specific model: 75192, 5200, 245, 1000xm4, 50mm."""
    tokens = tokenize(" ".join(_key_words(title)))
    return {t for t in tokens if sum(ch.isdigit() for ch in t) >= (3 if t.isdigit() else 2)}


def _matches(title: str, query: str, name: str, tags: str = "") -> bool:
    """A photo's name (plus tags) must share the query's words and contain
    every model number from the listing title."""
    n = tokenize(name.replace("_", " ").replace("-", " "))
    if n & _SKIP:
        return False
    c = n | tokenize(tags)
    q = tokenize(query)
    numbers = _model_numbers(title)
    first = next(iter(tokenize(query.split()[0])), "")
    if not (len(q & c) >= min(2, len(q)) and first in c and numbers <= c):
        return False
    # A shortened query can lose the product noun ("Brass Table" for a lamp), so
    # the photo must name it too, unless the full query or a model number matched.
    words = _key_words(title)
    nouns = [w for w in words if w.isalpha()]
    if numbers or not nouns or query == " ".join(words):
        return True
    return bool(tokenize(nouns[-1]) & c)


def _openverse(title: str, query: str) -> dict | None:
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
        {"q": query, "page_size": 10, "license_type": "commercial", "mature": "false"}
    )
    for r in _get(url).get("results", []):
        tags = " ".join(t.get("name", "") for t in r.get("tags") or [])
        if not _matches(title, query, r.get("title") or "", tags):
            continue
        return {
            "url": r.get("thumbnail") or r["url"],
            "page": r.get("foreign_landing_url") or "",
            "license": f"{(r.get('license') or '').upper()} {r.get('license_version') or ''}".strip(),
            "author": (r.get("creator") or "")[:120],
            "source": (r.get("source") or "openverse").replace("_", " ").title(),
        }
    return None


def _commons(title: str, query: str) -> dict | None:
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "format": "json",
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": 5,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": 480,
        "iiextmetadatafilter": "LicenseShortName|Artist",
    })
    pages = sorted(_get(url).get("query", {}).get("pages", {}).values(), key=lambda p: p["index"])
    for page in pages:
        license_ = _plain(page["imageinfo"][0].get("extmetadata", {}).get("LicenseShortName", {}).get("value", ""))
        if "NC" in license_.upper().split("-") or "ND" in license_.upper().split("-"):
            continue
        if not _matches(title, query, page["title"].removeprefix("File:")):
            continue
        info = page["imageinfo"][0]
        meta = info.get("extmetadata", {})
        return {
            "url": info.get("thumburl") or info["url"],
            "page": info.get("descriptionurl", ""),
            "license": license_,
            "author": _plain(meta.get("Artist", {}).get("value", ""))[:120],
            "source": "Wikimedia Commons",
        }
    return None


_throttled: set = set()  # providers that rate-limited us during this run


def find_image(title: str) -> tuple[dict | None, bool]:
    """Returns (image or None, whether every provider answered)."""
    complete = True
    for query in _queries(title):
        for provider in (_openverse, _commons):
            if provider in _throttled:
                complete = False
                continue
            try:
                found = provider(title, query)
            except urllib.error.HTTPError as exc:
                if exc.code == 429:
                    _throttled.add(provider)
                complete = False
                continue
            except OSError:
                complete = False  # network trouble with one provider; try the next
                continue
            if found:
                return {**found, "query": query}, True
    return None, complete


def lookup_images(titles: list[str], refresh: bool = False) -> dict[str, dict | None]:
    """Images for each title, using and updating the on-disk cache. A miss is
    cached only when every provider answered, so throttled lookups retry."""
    cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}
    found = {}
    for t in dict.fromkeys(titles):
        if not refresh and t in cache:
            found[t] = cache[t]
            continue
        image, complete = find_image(t)
        found[t] = image
        if image or complete:
            cache[t] = image
        else:
            cache.pop(t, None)  # unconfirmed miss: retry next run
    CACHE_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    return found
