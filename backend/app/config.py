"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load .env from project root or backend directory without overriding explicit env vars
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env", override=False)
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


class Settings(BaseModel):
    """Runtime settings for Talent Market Scout backend."""

    app_name: str = "Talent Market Scout"
    app_version: str = "1.0.0"

    # LLM configuration
    llm_provider: Literal["auto", "gemini", "openai", "anthropic"] = Field(
        default="auto"
    )
    google_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-sonnet-latest"

    # Jobs API configuration
    jobs_provider: Literal["adzuna", "arbeitnow"] = "adzuna"
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_default_country: str = "in"
    adzuna_results_per_page: int = Field(default=50, ge=1, le=50)
    adzuna_max_pages_per_query: int = Field(default=2, ge=1, le=10)
    adzuna_timeout_seconds: float = Field(default=20.0, ge=1.0, le=60.0)

    # Agent & analysis thresholds
    min_sufficient_postings: int = Field(default=12, ge=1, le=100)
    max_broadening_retries: int = Field(default=2, ge=0, le=2)
    analysis_batch_size: int = Field(default=200, ge=1, le=200)
    default_currency: str = "INR"

    # Persistence & API server
    database_path: str = str(_PROJECT_ROOT / "backend" / "data" / "scout_history.db")
    checkpoint_db_path: str = str(
        _PROJECT_ROOT / "backend" / "data" / "langgraph_checkpoints.db"
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )
    log_level: str = "INFO"

    @property
    def active_llm_provider(self) -> str | None:
        """Resolve which LLM provider is configured and selected."""
        pref = self.llm_provider.lower()
        if pref == "gemini" and self.google_api_key:
            return "gemini"
        if pref == "openai" and self.openai_api_key:
            return "openai"
        if pref == "anthropic" and self.anthropic_api_key:
            return "anthropic"
        if pref == "auto":
            if self.google_api_key:
                return "gemini"
            if self.openai_api_key:
                return "openai"
            if self.anthropic_api_key:
                return "anthropic"
        return None

    @property
    def adzuna_configured(self) -> bool:
        """Return True if real Adzuna credentials are present."""
        return bool(
            self.adzuna_app_id
            and self.adzuna_app_key
            and "your_adzuna" not in self.adzuna_app_id.lower()
            and "your_adzuna" not in self.adzuna_app_key.lower()
        )


def _clean_secret(val: str | None) -> str | None:
    if not val:
        return None
    stripped = val.strip()
    if not stripped or stripped.startswith("your_"):
        return None
    return stripped


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Create cached Settings instance from environment variables."""
    raw_cors = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    cors_list = [o.strip() for o in raw_cors.split(",") if o.strip()]

    raw_provider = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    if raw_provider not in {"auto", "gemini", "openai", "anthropic"}:
        raw_provider = "auto"

    raw_jobs_provider = os.getenv("JOBS_PROVIDER", "adzuna").strip().lower()
    if raw_jobs_provider not in {"adzuna", "arbeitnow"}:
        raw_jobs_provider = "adzuna"

    db_path = os.getenv(
        "DATABASE_PATH", str(_PROJECT_ROOT / "backend" / "data" / "scout_history.db")
    )
    ckpt_path = os.getenv(
        "CHECKPOINT_DB_PATH",
        str(_PROJECT_ROOT / "backend" / "data" / "langgraph_checkpoints.db"),
    )

    return Settings(
        llm_provider=raw_provider,  # type: ignore[arg-type]
        google_api_key=_clean_secret(
            os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        ),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        openai_api_key=_clean_secret(os.getenv("OPENAI_API_KEY")),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        anthropic_api_key=_clean_secret(os.getenv("ANTHROPIC_API_KEY")),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
        jobs_provider=raw_jobs_provider,  # type: ignore[arg-type]
        adzuna_app_id=_clean_secret(os.getenv("ADZUNA_APP_ID")),
        adzuna_app_key=_clean_secret(os.getenv("ADZUNA_APP_KEY")),
        adzuna_default_country=os.getenv("ADZUNA_DEFAULT_COUNTRY", "in").lower(),
        adzuna_results_per_page=int(os.getenv("ADZUNA_RESULTS_PER_PAGE", "50")),
        adzuna_max_pages_per_query=int(os.getenv("ADZUNA_MAX_PAGES_PER_QUERY", "2")),
        adzuna_timeout_seconds=float(os.getenv("ADZUNA_TIMEOUT_SECONDS", "20.0")),
        min_sufficient_postings=int(os.getenv("MIN_SUFFICIENT_POSTINGS", "12")),
        max_broadening_retries=min(2, int(os.getenv("MAX_BROADENING_RETRIES", "2"))),
        analysis_batch_size=min(200, int(os.getenv("ANALYSIS_BATCH_SIZE", "200"))),
        default_currency=os.getenv("TARGET_CURRENCY", "INR").upper(),
        database_path=db_path,
        checkpoint_db_path=ckpt_path,
        cors_origins=cors_list,
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
