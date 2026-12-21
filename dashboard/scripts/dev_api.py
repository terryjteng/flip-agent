"""Run the dashboard API locally on http://127.0.0.1:8787 (Vite proxies /api here).

    python dashboard/scripts/dev_api.py

Reads keys from the environment, or from a .env file in the repo root
(KEY=value lines; the file is git-ignored).
"""

import os
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from flip_agent.web import ApiHandler  # noqa: E402


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


if __name__ == "__main__":
    load_dotenv(REPO / ".env")
    port = int(os.environ.get("PORT", 8787))
    print(f"flip-agent API on http://127.0.0.1:{port}/api/status")
    ThreadingHTTPServer(("127.0.0.1", port), ApiHandler).serve_forever()
