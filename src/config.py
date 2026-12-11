"""Configuration loader and validation for Student Academic Assistant."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class ConfigurationError(RuntimeError):
    """Raised when required configuration such as OPENAI_API_KEY is missing."""


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables and .env file."""

    openai_api_key: str
    openai_model: str
    session_db_path: str
    trace_log_path: str
    enable_local_trace_console: bool


def _parse_bool(value: str | None, default: bool = True) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_settings(env_path: Path | None = None) -> Settings:
    """Load settings from .env (if present) and environment variables."""
    dotenv_file = env_path or (PROJECT_ROOT / ".env")
    load_dotenv(dotenv_path=dotenv_file, override=False)

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        session_db_path=os.getenv("SESSION_DB_PATH", "data/student_sessions.db").strip()
        or "data/student_sessions.db",
        trace_log_path=os.getenv("TRACE_LOG_PATH", "logs/traces.json").strip()
        or "logs/traces.json",
        enable_local_trace_console=_parse_bool(
            os.getenv("ENABLE_LOCAL_TRACE_CONSOLE"), default=True
        ),
    )


def validate_api_key(settings: Settings | None = None) -> Settings:
    """Verify OPENAI_API_KEY is present and not left as the example placeholder."""
    cfg = settings or load_settings()
    if not cfg.openai_api_key or cfg.openai_api_key == "your_openai_api_key_here":
        raise ConfigurationError(
            "OPENAI_API_KEY is missing or still set to the placeholder value.\n"
            "1. Copy '.env.example' to '.env'\n"
            "2. Put your real OpenAI API key inside '.env'\n"
            "3. Re-run the program."
        )
    return cfg
