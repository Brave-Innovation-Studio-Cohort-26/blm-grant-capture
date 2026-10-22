"""Settings loaded from environment variables (or grant-pipeline/.env locally).

Everything except DATABASE_URL is optional here so that partial runs work;
the module that needs a value checks for it and fails with a clear message.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    supabase_db_password: str | None = None
    supabase_db_user: str = "grants_app"
    cors_origins: str = "http://127.0.0.1:8001,http://localhost:8001"
    api_access_token: str | None = None

    # Gmail: OAuth client from Google Cloud plus a refresh token for the grant mailbox.
    gmail_client_id: str | None = None
    gmail_client_secret: str | None = None
    gmail_refresh_token: str | None = None
    gmail_label: str = "opportunities"
    gmail_max_messages: int = 50

    # "gemini" in production; "ollama" runs a local model such as Llama for testing.
    llm_provider: Literal["gemini", "ollama"] = "gemini"

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"

    # host.docker.internal reaches Ollama on the Mac from inside a container;
    # use http://localhost:11434 when running outside Docker.
    ollama_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_context: int = 32768
    # Seconds per email; long digests on a CPU-only machine can take 15+ minutes.
    ollama_timeout: int = 1800

    # Railway bucket; these names match the variables Railway provides.
    bucket: str | None = None
    endpoint: str | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    region: str = "auto"

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def require(name: str) -> str:
    """Return a setting or stop with a message naming the missing variable."""

    value = getattr(get_settings(), name)
    if not value:
        raise RuntimeError(f"{name.upper()} must be set to run this step")
    return value
