"""Vercel entrypoint.

Vercel builds its Python function from the repository root and imports `app` from this file. The
application itself lives in backend/app; on a laptop or a long-lived server run it from backend/
with `uvicorn app.main:app` as the README says. This file only puts backend/ on the import path.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.main import app  # noqa: E402  (the import must follow the path change)

__all__ = ["app"]
