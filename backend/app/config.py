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

# Languages the pipeline supports. The LLM handles any of them; UI strings exist for en + hi.
LANGUAGES: dict[str, dict[str, str]] = {
    "hi": {"name": "Hindi", "native": "हिन्दी", "bcp47": "hi-IN"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "bcp47": "kn-IN"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "bcp47": "ta-IN"},
    "te": {"name": "Telugu", "native": "తెలుగు", "bcp47": "te-IN"},
    "mr": {"name": "Marathi", "native": "मराठी", "bcp47": "mr-IN"},
    "bn": {"name": "Bengali", "native": "বাংলা", "bcp47": "bn-IN"},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "bcp47": "gu-IN"},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "bcp47": "ml-IN"},
    "pa": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "bcp47": "pa-IN"},
    "or": {"name": "Odia", "native": "ଓଡ଼ିଆ", "bcp47": "or-IN"},
    "en": {"name": "English", "native": "English", "bcp47": "en-IN"},
}

READING_LEVELS: dict[str, dict[str, str]] = {
    "basic": {
        "label": "Basic",
        "description": "Class 6-7 reader: short sentences, everyday examples",
    },
    "standard": {
        "label": "Standard",
        "description": "Class 9-10 reader: every concept kept, clear sentences",
    },
    "exam": {
        "label": "Exam",
        "description": "Class 11-12 / college: exam-ready, English terms kept, formulae intact",
    },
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
    verify_model: str
    effort: str
    db_path: Path
    max_concurrency: int
    max_sections: int
    skip_verify: bool
    usd_to_inr: float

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
    effort = (os.environ.get("SAMAJH_EFFORT") or "medium").strip().lower()
    if effort not in {"low", "medium", "high"}:
        effort = "medium"
    return Settings(
        provider=provider,
        model=model,
        verify_model=os.environ.get("SAMAJH_VERIFY_MODEL") or model,
        effort=effort,
        db_path=db_path,
        max_concurrency=int(os.environ.get("SAMAJH_MAX_CONCURRENCY") or 3),
        max_sections=int(os.environ.get("SAMAJH_MAX_SECTIONS") or 12),
        skip_verify=_env_bool("SAMAJH_SKIP_VERIFY", False),
        usd_to_inr=float(os.environ.get("SAMAJH_USD_TO_INR") or 84),
    )
