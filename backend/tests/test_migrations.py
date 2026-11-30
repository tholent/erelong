"""ADR-017: each migration has a test that upgrades a database made by the release before it, with
its rows in, and shows the rows are still there."""

from pathlib import Path

from alembic import command
from sqlalchemy import text

from erelong.migrate import alembic_config, upgrade
from tests.test_database import fresh_engine


def test_0002_keeps_what_0001_stored_and_adds_the_board_tables(tmp_path: Path) -> None:
    engine = fresh_engine(tmp_path)
    command.upgrade(alembic_config(engine), "0001")  # the database the M0 release made
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO household (id, slot, name, created_at) "
                "VALUES ('H1', 1, 'The Test House', '2026-11-30 10:00:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO member (id, household_id, name, name_key, role, password_hash, tz, "
                "created_at) VALUES ('M1', 'H1', 'Robin', 'robin', 'adult', 'x', 'UTC', "
                "'2026-11-30 10:00:00')"
            )
        )

    upgrade(engine)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT name FROM household")).scalar() == "The Test House"
        assert connection.execute(text("SELECT name, role FROM member")).one() == ("Robin", "adult")
        # The new tables are there and empty, and a board can be made against the old rows.
        counts = connection.execute(
            text(
                "SELECT (SELECT count(*) FROM board), (SELECT count(*) FROM board_column), "
                "(SELECT count(*) FROM card), (SELECT count(*) FROM checklist_item), "
                "(SELECT count(*) FROM card_assignee)"
            )
        ).one()
        assert tuple(counts) == (0, 0, 0, 0, 0)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO board (id, household_id, owner_id, name, kind, visibility, "
                "created_at) VALUES ('B1', 'H1', 'M1', 'Groceries', 'kanban', 'household', "
                "'2026-11-30 10:00:00')"
            )
        )
