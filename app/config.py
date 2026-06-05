"""Application settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    vetos_api_key: str = "change-me-shared-with-vetos"
    vetos_api_base_url: str = "http://localhost:8000"
    database_url: str = "sqlite:///./petos.db"
    port: int = 8001


@lru_cache
def get_settings() -> Settings:
    return Settings()
