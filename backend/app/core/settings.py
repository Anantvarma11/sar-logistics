"""Configuration from environment variables, or a local .env file that Git ignores."""

import os
from functools import lru_cache
from typing import Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.tls import verified


class Settings(BaseSettings):
    # SAR_ENV_FILE lets a command target another database without editing .env.
    # An error about a setting must not repeat the values, as an address holds a password.
    model_config = SettingsConfigDict(
        env_file=os.environ.get("SAR_ENV_FILE", ".env"), extra="ignore", hide_input_in_errors=True
    )

    # The strict settings are the default, so forgetting APP_ENV can never weaken a deployment.
    app_env: Literal["production", "development", "test"] = "production"
    app_origin: str
    database_url: str
    database_url_unpooled: str | None = None

    @field_validator("database_url", "database_url_unpooled")
    @classmethod
    def use_psycopg_driver(cls, value: str | None) -> str | None:
        return to_psycopg_url(value) if value else value

    @field_validator("app_origin")
    @classmethod
    def strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def check_the_database_server(self) -> Self:
        """The app, migrations and commands all read the addresses here, so none can skip this.

        If it fails, there are no settings, and nothing starts.
        """
        if self.is_production:
            self.database_url = verified(self.database_url)
            if self.database_url_unpooled:
                self.database_url_unpooled = verified(self.database_url_unpooled)
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def session_cookie_name(self) -> str:
        # Browsers accept a __Host- cookie only when it is Secure, has Path=/ and has no Domain.
        return "__Host-sar_session" if self.is_production else "sar_session"


def to_psycopg_url(url: str) -> str:
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
