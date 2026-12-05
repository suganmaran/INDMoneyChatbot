"""Vercel FastAPI entrypoint.

Vercel detects a top-level `app` variable in app.py/main.py.
This file re-exports the FastAPI app from `server.main`.
"""

from server.main import app  # noqa: F401
