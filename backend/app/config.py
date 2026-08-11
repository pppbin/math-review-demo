from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: str = "mock"
    model_id: str = "mock-model"
    hf_token: str | None = None
    hf_base_url: str | None = None
    gemini_api_key: str | None = None
    gemini_base_url: str | None = None
    llm_timeout_seconds: int = 120

    database_url: str = "sqlite:///./math_review.db"

    cors_allow_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
