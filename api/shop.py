"""Vercel Python function: see src/flip_agent/web.py for the API."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from flip_agent.web import ApiHandler  # noqa: E402


class handler(ApiHandler):
    pass
