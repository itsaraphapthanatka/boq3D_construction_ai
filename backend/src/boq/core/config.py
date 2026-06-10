"""Application settings, loaded from the environment (12-factor).

All variables use the ``BOQ_`` prefix. See ``.env.example``.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_JWT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BOQ_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "boq-backend"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Logging
    log_level: str = "INFO"
    log_json: bool = True

    # CORS — JSON list, e.g. '["http://localhost:5173"]'
    cors_origins: list[str] = Field(default_factory=list)

    # Database (async SQLAlchemy). Prod: asyncpg; dev/test default: in-memory sqlite.
    database_url: str = "sqlite+aiosqlite://"
    db_echo: bool = False

    # Redis (Arq queue / cache / rate-limit).
    redis_url: str | None = None
    qdrant_url: str | None = None

    # File storage (ADR-009 — local now, S3/MinIO-ready behind StoragePort).
    storage_backend: str = "local"
    storage_local_path: str = "./var/ifc-storage"
    max_upload_bytes: int = 524_288_000  # 500 MiB

    # Authentication / JWT
    jwt_secret: str = _DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 900  # 15 minutes
    refresh_token_ttl_seconds: int = 1_209_600  # 14 days

    # First-run bootstrap of an admin (optional; skipped if unset).
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None
    bootstrap_org_name: str = "Default Organization"

    # LLM assistant (M7.2). Key supplied via env (BOQ_LLM_API_KEY); the assistant degrades
    # gracefully to "not configured" when unset. Provider-agnostic behind LlmPort
    # (``openai`` | ``gemini``). llm_base_url is an optional override — unset, each provider uses
    # its own default endpoint (OpenAI api.openai.com; Gemini generativelanguage.googleapis.com).
    llm_provider: str = "openai"
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str | None = None
    llm_timeout_seconds: float = 30.0

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @model_validator(mode="after")
    def _require_secret_in_production(self) -> Settings:
        if self.is_production and self.jwt_secret == _DEFAULT_JWT_SECRET:
            raise ValueError("BOQ_JWT_SECRET must be set to a non-default value in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
