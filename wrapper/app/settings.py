from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, case_sensitive=False)

    compreface_url: str = "http://compreface-fe"
    compreface_api_key: str = ""

    match_threshold: float = 0.75
    warning_threshold: float = 0.50

    enroll_admin_token: str = ""  # optional

    # Postgres connection string for wrapper metadata storage.
    # Example (docker-compose): postgresql://wrapper:wrapper@wrapper-postgres-db:5432/wrapper
    database_url: str = "postgresql://wrapper:wrapper@wrapper-postgres-db:5432/wrapper"


settings = Settings()
