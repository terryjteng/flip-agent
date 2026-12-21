"""Small JSON-over-HTTP helper for live sources (standard library only)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "flip-agent/0.2 (+https://github.com/terryjteng/flip-agent)"


class SourceError(RuntimeError):
    """A live source failed in a way worth showing to the user."""


def request_json(
    url: str,
    *,
    params: dict | None = None,
    data: dict | None = None,
    headers: dict | None = None,
    timeout: float = 20,
) -> dict:
    """GET (or POST form ``data``) and decode a JSON response.

    HTTP errors raise SourceError carrying the server's message when it sends
    one, so a bad key reads as "invalid client" rather than "HTTP 401".
    """
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT, **(headers or {})})
    if body is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        try:
            j = json.loads(detail)
            detail = (
                j.get("error_description")
                or (j.get("errors") or [{}])[0].get("message")
                or j.get("error")
                or detail
            )
        except (ValueError, AttributeError, IndexError):
            pass
        raise SourceError(f"HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SourceError(f"Network error: {getattr(exc, 'reason', exc)}") from exc
