"""Settings, read from the environment (prefix ``ERELONG_``; ``DATABASE_URL`` is also honoured)."""

import re
from functools import cached_property
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

_HOST_NAME = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*")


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
    # The one host name the family reaches erelong by (for example erelong.home.example). When it is
    # set and ERELONG_ALLOWED_HOSTS is not, the server answers to that name only (see host_names).
    domain: str = ""
    # Host names this server answers to, spelled out. When set it wins over the domain. Empty means
    # any, unless a domain is set.
    allowed_hosts: Annotated[list[str], NoDecode] = []
    # Extra origins (scheme://host[:port]) allowed to make changing requests, for odd proxy setups.
    trusted_origins: Annotated[list[str], NoDecode] = []
    # Names of feature switches that are on. Every other switch is off.
    features: Annotated[list[str], NoDecode] = []
    # When true and a household exists, the server prints a new one-time setup code at start, which
    # lets whoever holds it set a new password for an adult (ADR-018). Remove it after use.
    new_setup_code: bool = False

    @field_validator("trusted_origins", "features", "allowed_hosts", mode="before")
    @classmethod
    def _split_commas(cls, value: object) -> object:
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value

    @field_validator("domain", mode="before")
    @classmethod
    def _bare_host_name(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        name = value.strip().lower()
        if not name:
            return ""
        problems = []
        if "://" in name:
            problems.append("a scheme such as https://")
        if "@" in name:
            problems.append("a user name and @")
        if "/" in name.replace("://", ""):
            problems.append("a slash or path")
        if ":" in name.replace("://", ""):
            problems.append("a port")
        if any(ch.isspace() for ch in name):
            problems.append("spaces")
        if problems or not _HOST_NAME.fullmatch(name):
            wrong = " and ".join(problems) or "characters a host name cannot have"
            raise ValueError(
                f"ERELONG_DOMAIN has {wrong}. Write the bare host name only, "
                "for example erelong.home.example"
            )
        return name

    @property
    def host_names(self) -> list[str]:
        """The host names the server answers to; empty means any. Spelled-out hosts win; a domain
        alone also lets the container's own health check (127.0.0.1) through."""
        if self.allowed_hosts:
            return list(self.allowed_hosts)
        if self.domain:
            return [self.domain, "localhost", "127.0.0.1"]
        return []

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
