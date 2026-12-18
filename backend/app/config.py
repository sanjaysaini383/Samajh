"""Runtime configuration. Reads backend/.env (if present) and environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
SAMPLE_DIR = BACKEND_DIR / "sample_data"
GLOSSARY_DIR = BACKEND_DIR / "glossary"


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines). Existing env vars win."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BACKEND_DIR / ".env")

# A language is supported when it has a glossary file (backend/glossary/<code>.csv) and UI strings.
# Hindi is the pilot language. Kannada is next and needs a glossary anchored to the Karnataka
# state textbooks, not a pipeline change.
LANGUAGES: dict[str, dict[str, str]] = {
    "hi": {"name": "Hindi", "native": "हिन्दी", "bcp47": "hi-IN"},
}

# USD per million tokens (input, output). Used only for the cost estimate shown in the UI.
MODEL_PRICES_USD_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    review_model: str
    effort: str
    db_path: Path
    max_concurrency: int
    max_sections: int
    skip_review: bool
    usd_to_inr: float
    glossary_dir: Path = GLOSSARY_DIR
    api_token: str = ""  # when set, creating lessons, retrying and asking need the X-Samajh-Token header
    daily_budget_inr: float = 0.0  # 0 = no cap; otherwise new generation stops when today's estimated spend passes it

    @property
    def has_credentials(self) -> bool:
        return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def get_settings() -> Settings:
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    provider = (os.environ.get("LLM_PROVIDER") or ("anthropic" if has_key else "mock")).strip().lower()
    if provider not in {"anthropic", "mock"}:
        raise ValueError(f"LLM_PROVIDER must be 'anthropic' or 'mock', got {provider!r}")
    model = os.environ.get("SAMAJH_MODEL") or "claude-opus-5-5"
    db_path = Path(os.environ.get("SAMAJH_DB_PATH") or "data/samajh.db")
    if not db_path.is_absolute():
        db_path = BACKEND_DIR / db_path
    effort = (os.environ.get("SAMAJH_EFFORT") or "high").strip().lower()
    if effort not in {"low", "medium", "high"}:
        effort = "high"
    return Settings(
        provider=provider,
        model=model,
        review_model=os.environ.get("SAMAJH_REVIEW_MODEL") or "claude-haiku-5-5",
        effort=effort,
        db_path=db_path,
        max_concurrency=int(os.environ.get("SAMAJH_MAX_CONCURRENCY") or 4),
        max_sections=int(os.environ.get("SAMAJH_MAX_SECTIONS") or 12),
        skip_review=_env_bool("SAMAJH_SKIP_REVIEW", False),
        usd_to_inr=float(os.environ.get("SAMAJH_USD_TO_INR") or 85),
        glossary_dir=Path(os.environ.get("SAMAJH_GLOSSARY_DIR") or GLOSSARY_DIR),
        api_token=(os.environ.get("SAMAJH_API_TOKEN") or "").strip(),
        daily_budget_inr=float(os.environ.get("SAMAJH_DAILY_BUDGET_INR") or 0),
    )
