"""
Centralized application configuration.

All secrets/config come from environment variables (.env in development).
Never hardcode API keys. Never expose these values to the frontend.
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql+psycopg://factorymind:factorymind@localhost:5432/factorymind"

    # LLM
    llm_provider: Literal["openai", "anthropic"] = "anthropic"
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    llm_model_openai: str = "gpt-4o-mini"
    llm_model_anthropic: str = "claude-sonnet-4-6"

    # Embeddings
    embedding_provider: Literal["openai", "local"] = "local"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # App
    app_env: str = "development"
    backend_cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.backend_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
