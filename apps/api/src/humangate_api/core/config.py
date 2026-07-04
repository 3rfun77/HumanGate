from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "HumanGate API"
    version: str = "0.1.0"
    environment: str = "development"
    database_url: str = "postgresql+asyncpg://humangate:humangate@localhost:55432/humangate"
    redis_url: str = "redis://localhost:56379/0"
    token_signing_secret: str = "change-me-development-token-signing-secret"
    privacy_salt: str = "change-me-development-privacy-salt"
    admin_token_ttl_seconds: int = 3600

    model_config = SettingsConfigDict(env_prefix="HUMANGATE_", env_file=".env")


@lru_cache
def get_settings() -> Settings:
    return Settings()
