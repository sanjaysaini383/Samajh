"""List the Gemini models the configured key can call, so SAMAJH_MODEL can be set to a real name.

  cd backend && .venv/Scripts/python ../scripts/gemini_models.py

Reads GEMINI_API_KEY (or GOOGLE_API_KEY) from the environment or backend/.env.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> int:
    load_env(Path(__file__).resolve().parent.parent / "backend" / ".env")
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        print("Set GEMINI_API_KEY in backend/.env first (a key from Google AI Studio).", file=sys.stderr)
        return 1
    from google import genai

    client = genai.Client()
    rows = []
    for m in client.models.list():
        actions = getattr(m, "supported_actions", None) or []
        if "generateContent" not in actions:
            continue
        name = (m.name or "").removeprefix("models/")
        rows.append((name, m.display_name or "", getattr(m, "input_token_limit", None) or 0, getattr(m, "output_token_limit", None) or 0))
    rows.sort()
    print(f"{'model id':<40} {'display name':<36} {'in':>9} {'out':>7}")
    for name, display, i, o in rows:
        print(f"{name:<40} {display[:36]:<36} {i:>9} {o:>7}")
    print(f"\n{len(rows)} models support generateContent. Put one in backend/.env as SAMAJH_MODEL and a cheaper one as SAMAJH_REVIEW_MODEL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
