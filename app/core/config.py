"""Application settings, read from environment variables and an optional .env file.

Every setting is checked once, at startup. If a required secret is missing or a
value is invalid, the app stops at once with a message that names each problem
setting (never its value).

Check your own settings from the project root:

    python -m app.core.config
"""

from __future__ import annotations

import re
import sys
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Only these two index schemas exist. Matching the name exactly also means it is
# safe to place in SQL later.
SCHEMA_RE = re.compile(r"^rag_(staging|prod)$")


class ConfigError(RuntimeError):
    """Settings are missing or invalid. The message names each problem setting."""


class Settings(BaseSettings):
    """All configuration. Field names map to upper-case environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    # Where this copy of the app runs, and how verbose it is.
    app_env: Literal["development", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Database: the connection string and which index schema to use.
    database_url: SecretStr
    rag_schema: str = "rag_staging"

    # Google Gemini: one key for embeddings and answers.
    gemini_api_key: SecretStr
    embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = Field(default=1536, gt=0, le=3072)
    llm_model: str = "gemini-3.5-flash-lite"

    # Cost control. The daily spend cap (step 31) is derived from this.
    monthly_budget_usd: float = Field(default=5.0, gt=0)

    @field_validator("database_url")
    @classmethod
    def _database_url_scheme(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith(("postgresql://", "postgres://")):
            raise ValueError("must be a PostgreSQL connection string starting with postgresql://")
        return value

    @field_validator("gemini_api_key")
    @classmethod
    def _api_key_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("must not be empty")
        return value

    @field_validator("rag_schema")
    @classmethod
    def _schema_is_known(cls, value: str) -> str:
        if not SCHEMA_RE.fullmatch(value):
            raise ValueError("must be 'rag_staging' or 'rag_prod'")
        return value

    @model_validator(mode="after")
    def _schema_matches_environment(self) -> Settings:
        # Guards against building into the wrong index by accident.
        if self.rag_schema == "rag_prod" and self.app_env != "production":
            raise ValueError("RAG_SCHEMA=rag_prod is only allowed when APP_ENV=production")
        if self.app_env == "production" and self.rag_schema != "rag_prod":
            raise ValueError("APP_ENV=production requires RAG_SCHEMA=rag_prod")
        return self


def _describe(exc: ValidationError) -> str:
    lines = []
    for error in exc.errors():
        name = str(error["loc"][0]).upper() if error["loc"] else "SETTINGS"
        if error["type"] == "missing":
            lines.append(f"  - {name}: missing. Set it in the environment or in .env")
        else:
            # Only the message is shown, never the value, so secrets cannot leak.
            message = error["msg"].removeprefix("Value error, ")
            lines.append(f"  - {name}: {message}")
    return "Settings are missing or invalid:\n" + "\n".join(lines)


def load_settings(env_file: str | None = ".env") -> Settings:
    """Read and check the settings. Pass env_file=None to ignore any .env file."""
    try:
        return Settings(_env_file=env_file)
    except ValidationError as exc:
        raise ConfigError(_describe(exc)) from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """The settings for the running app, loaded once and then reused."""
    return load_settings()


def main() -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 1
    for name, value in settings.model_dump().items():
        print(f"{name.upper():24}{value}")  # secrets print as **********
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
