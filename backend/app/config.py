from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str = ""
    database_url: str = "sqlite+aiosqlite:///./arya.db"
    allowed_origins: str = "http://localhost:5173"
    parse_model: str = "gemini-2.5-flash"
    reasoning_model: str = "gemini-2.5-flash"
    embedding_model: str = "gemini-embedding-001"

    redis_url: str = ""
    cache_ttl_seconds: int = 60 * 60 * 24

    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 1.0
    sentry_environment: str = "dev"

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
