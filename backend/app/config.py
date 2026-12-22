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
    # Gemini, from the pricing page read on 20 Dec 2026; 3.8 and 3.6 Flash use the price that
    # applies from 1 Jan 2027. Thinking tokens are billed as output. The free tier is INR 0.
    "gemini-4-carbon": (4.00, 20.00),
    "gemini-4-neon": (3.00, 15.00),
    "gemini-helium": (1.50, 7.50),
    "gemini-4-hydrogen": (1.50, 7.50),
    "gemini-3.8-flash": (1.50, 7.50),
    "gemini-3.6-flash": (1.50, 7.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3-flash-preview": (0.50, 3.00),
    "gemini-2.5-flash-lite": (0.10, 0.40),
}

PROVIDERS = {"anthropic", "gemini", "mock"}
# (main model, review model) when SAMAJH_MODEL / SAMAJH_REVIEW_MODEL are not set.
DEFAULT_MODELS = {
    "anthropic": ("claude-opus-5-5", "claude-haiku-5-5"),
    "gemini": ("gemini-helium", "gemini-3.5-flash-lite"),
    "mock": ("claude-opus-5-5", "claude-haiku-5-5"),
}
MODEL_PREFIX = {"anthropic": "claude", "gemini": "gemini"}


def _model_for(provider: str, value: str | None, default: str) -> str:
    """A model name left over from another provider's setup is not sent to this one."""
    value = (value or "").strip()
    prefix = MODEL_PREFIX.get(provider)
    if not value or (prefix and not value.startswith(prefix)):
        return default
    return value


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
    database_url: str = ""  # a postgres:// URL; when set, the store uses it instead of db_path
    generation: str = "server"  # server: chapters are written in a background task. client: the open lesson page asks for each piece of work (serverless hosts)
    step_seconds: float = 150.0  # client mode: how long one /step call keeps working before it answers
    max_upload_mb: int = 10

    @property
    def has_credentials(self) -> bool:
        return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))


def get_settings() -> Settings:
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    has_gemini = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    default_provider = "anthropic" if has_anthropic else "gemini" if has_gemini else "mock"
    provider = (os.environ.get("LLM_PROVIDER") or default_provider).strip().lower()
    if provider not in PROVIDERS:
        raise ValueError(f"LLM_PROVIDER must be one of {sorted(PROVIDERS)}, got {provider!r}")
    main_default, review_default = DEFAULT_MODELS[provider]
    model = _model_for(provider, os.environ.get("SAMAJH_MODEL"), main_default)
    # Vercel sets VERCEL=1. Its disk is read-only except /tmp and a function cannot keep working after it
    # has answered, so the defaults there are a temporary SQLite file (until a DATABASE_URL is set) and
    # client-driven generation. Both can be overridden.
    serverless = bool(os.environ.get("VERCEL"))
    database_url = (os.environ.get("SAMAJH_DATABASE_URL") or os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or "").strip()
    db_path = Path(os.environ.get("SAMAJH_DB_PATH") or ("/tmp/samajh.db" if serverless else "data/samajh.db"))
    generation = (os.environ.get("SAMAJH_GENERATION_MODE") or ("client" if serverless else "server")).strip().lower()
    if generation not in {"server", "client"}:
        raise ValueError(f"SAMAJH_GENERATION_MODE must be server or client, got {generation!r}")
    if not db_path.is_absolute():
        db_path = BACKEND_DIR / db_path
    effort = (os.environ.get("SAMAJH_EFFORT") or "high").strip().lower()
    if effort not in {"low", "medium", "high"}:
        effort = "high"
    return Settings(
        provider=provider,
        model=model,
        review_model=_model_for(provider, os.environ.get("SAMAJH_REVIEW_MODEL"), review_default),
        effort=effort,
        db_path=db_path,
        max_concurrency=int(os.environ.get("SAMAJH_MAX_CONCURRENCY") or (1 if provider == "gemini" else 4)),  # Gemini free tier: 5 requests a minute per model
        max_sections=int(os.environ.get("SAMAJH_MAX_SECTIONS") or 12),
        skip_review=_env_bool("SAMAJH_SKIP_REVIEW", False),
        usd_to_inr=float(os.environ.get("SAMAJH_USD_TO_INR") or 85),
        glossary_dir=Path(os.environ.get("SAMAJH_GLOSSARY_DIR") or GLOSSARY_DIR),
        api_token=(os.environ.get("SAMAJH_API_TOKEN") or "").strip(),
        database_url=database_url,
        generation=generation,
        step_seconds=float(os.environ.get("SAMAJH_STEP_SECONDS") or 150),
        max_upload_mb=int(os.environ.get("SAMAJH_MAX_UPLOAD_MB") or (4 if serverless else 10)),  # Vercel accepts request bodies up to 4.5 MB
        daily_budget_inr=float(os.environ.get("SAMAJH_DAILY_BUDGET_INR") or 0),
    )
