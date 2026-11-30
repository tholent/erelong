"""The migrations build exactly the schema the models describe, on SQLite and on PostgreSQL."""

import os
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import MetaData, create_engine, inspect, text

from erelong import models  # noqa: F401
from erelong.db import Base, make_engine
from erelong.migrate import upgrade


def fresh_engine(tmp_path: Path):  # type: ignore[no-untyped-def]
    url = os.environ.get("ERELONG_TEST_DATABASE_URL")
    if url:
        scratch = create_engine(url)
        metadata = MetaData()
        metadata.reflect(scratch)
        metadata.drop_all(scratch)
        with scratch.begin() as connection:
            connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
        scratch.dispose()
        return make_engine(url)
    return make_engine(f"sqlite:///{tmp_path / 'm.db'}")


def test_the_migrations_match_the_models(tmp_path: Path) -> None:
    engine = fresh_engine(tmp_path)
    upgrade(engine)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_running_the_migrations_twice_changes_nothing(tmp_path: Path) -> None:
    engine = fresh_engine(tmp_path)
    upgrade(engine)
    upgrade(engine)
    assert {"household", "member", "auth_session", "invite"} <= set(
        inspect(engine).get_table_names()
    )


def test_sqlite_runs_in_wal_mode_with_foreign_keys_on(tmp_path: Path) -> None:
    engine = make_engine(f"sqlite:///{tmp_path / 'w.db'}")
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
