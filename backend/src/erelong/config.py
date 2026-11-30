"""Settings, read from the environment (prefix ``ERELONG_``; ``DATABASE_URL`` is also honoured)."""

from functools import cached_property
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ERELONG_", extra="ignore")

    data_dir: Path = Path("./data")
    database_url: str | None = Field(
        default=None, validation_alias=AliasChoices("DATABASE_URL", "ERELONG_DATABASE_URL")
    )
    web_dir: Path | None = None
    git_commit: str = "unknown"

    # "auto" sets the Secure flag on the session cookie when the request came in over HTTPS.
    cookie_secure: Literal["auto", "true", "false"] = "auto"
    session_days: int = Field(default=30, ge=1)
    invite_days: int = Field(default=7, ge=1)
    # Addresses of reverse proxies whose X-Forwarded-For / -Proto headers are believed. Anyone else
    # who sends them is ignored, so a visitor cannot pretend to be another address.
    trusted_proxies: str = "127.0.0.1"
    # Host names this server answers to (for example erelong.home.example). Empty means any, which
    # is fine on a home network; name them if the server can be reached from outside it.
    allowed_hosts: Annotated[list[str], NoDecode] = []
    # Extra origins (scheme://host[:port]) allowed to make changing requests, for odd proxy setups.
    trusted_origins: Annotated[list[str], NoDecode] = []
    # Names of feature switches that are on. Every other switch is off.
    features: Annotated[list[str], NoDecode] = []

    @field_validator("trusted_origins", "features", "allowed_hosts", mode="before")
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @cached_property
    def resolved_database_url(self) -> str:
        if self.database_url:
            url = self.database_url
            # Plain postgres:// and postgresql:// URLs get the psycopg 3 driver.
            for prefix in ("postgres://", "postgresql://"):
                if url.startswith(prefix):
                    return "postgresql+psycopg://" + url[len(prefix) :]
            return url
        return f"sqlite:///{(self.data_dir / 'erelong.db').resolve()}"
