"""Settings as the container gets them: from environment variables, as plain text."""

from pathlib import Path

import pytest

from erelong.config import Settings


def test_lists_are_written_with_commas_in_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ERELONG_FEATURES", "gift-lists, boards")
    monkeypatch.setenv("ERELONG_TRUSTED_ORIGINS", "https://erelong.home.example")
    monkeypatch.setenv("ERELONG_ALLOWED_HOSTS", "erelong.home.example,localhost")
    settings = Settings()
    assert settings.features == ["gift-lists", "boards"]
    assert settings.trusted_origins == ["https://erelong.home.example"]
    assert settings.allowed_hosts == ["erelong.home.example", "localhost"]


def test_nothing_set_means_nothing_on(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ERELONG_FEATURES", "ERELONG_TRUSTED_ORIGINS", "ERELONG_ALLOWED_HOSTS"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings()
    assert (settings.features, settings.trusted_origins, settings.allowed_hosts) == ([], [], [])


def test_the_database_url_comes_from_database_url_and_postgres_gets_its_driver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db/erelong")
    assert Settings().resolved_database_url == "postgresql+psycopg://u:p@db/erelong"
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@db/erelong")
    assert Settings().resolved_database_url == "postgresql+psycopg://u:p@db/erelong"


def test_without_a_database_url_it_is_a_sqlite_file_in_the_data_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ERELONG_DATABASE_URL", raising=False)
    url = Settings(data_dir=tmp_path).resolved_database_url
    assert url.startswith("sqlite:///") and url.endswith("/erelong.db")
