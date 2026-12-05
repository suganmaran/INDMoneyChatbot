"""Vercel FastAPI entrypoint.

Vercel detects a top-level pp variable in app.py/main.py.
This file re-exports the FastAPI app from server.main.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.main import app  # noqa: F401
