"""Settings loaded from dashboard/.env locally or deployment secrets."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    api_database_url: str | None = None
    worker_database_url: str | None = None
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    cron_secret: str | None = None
    auth_cookie_secure: bool = True
    # Same-origin deployments need no CORS exceptions. Local dashboard origins
    # must be opted into explicitly via CORS_ORIGINS.
    cors_origins: str = ""

    gmail_client_id: str | None = None
    gmail_client_secret: str | None = None
    gmail_refresh_token: str | None = None
    gmail_label: str = "opportunities"
    gmail_scan_max_pages: int = Field(default=10, ge=1, le=20)
    gmail_batch_size: int = Field(default=5, ge=1, le=20)
    gmail_batch_time_budget_seconds: int = Field(default=240, ge=30, le=270)

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    anthropic_effort: Literal["low", "medium", "high", "xhigh", "max"] = "high"

    # Finds each grant's application page by web search. A batch size of 0 turns it off.
    application_link_model: str = "claude-sonnet-5-5"
    application_link_batch_size: int = Field(default=10, ge=0, le=20)

    # Grant Finder (Claude Managed Agent). Site logins live in the agent's vault
    # on the Claude Platform, never here; only the IDs are configured.
    grant_finder_agent_id: str | None = None
    grant_finder_environment_id: str | None = None
    grant_finder_vault_id: str | None = None
    grant_finder_budget_usd: str = Field(default="10", pattern=r"^\d{1,3}(\.\d{1,2})?$")
    grant_finder_max_run_hours: int = Field(default=24, ge=1, le=72)

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    llm_provider: Literal["claude", "gemini", "ollama"] = "claude"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_context: int = 32768
    ollama_timeout: int = 1800

    supabase_storage_bucket: str | None = None
    supabase_s3_endpoint: str | None = None
    supabase_s3_access_key: str | None = None
    supabase_s3_secret_key: str | None = None
    supabase_s3_region: str = "us-east-1"

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def require(name: str) -> str:
    """Return a setting or fail with a message naming the missing variable."""

    value = getattr(get_settings(), name)
    if not value:
        raise RuntimeError(f"{name.upper()} must be set to run this step")
    return value
