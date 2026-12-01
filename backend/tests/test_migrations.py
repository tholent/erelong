"""ADR-017: each migration has a test that upgrades a database made by the release before it, with
its rows in, and shows the rows are still there."""

from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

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


def test_0003_keeps_what_0002_stored_and_gives_each_member_a_colour(tmp_path: Path) -> None:
    engine = fresh_engine(tmp_path)
    command.upgrade(alembic_config(engine), "0002")  # the database the first M1 release made
    people = [(f"M{n}", "H1", f"Person {n}", f"2026-11-30 10:0{n}:00") for n in range(1, 10)]
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO household (id, slot, name, created_at) "
                "VALUES ('H1', 1, 'The Test House', '2026-11-30 09:00:00')"
            )
        )
        # Listed out of order, to show the colours follow when each person was made.
        for member_id, household_id, name, made in reversed(people):
            connection.execute(
                text(
                    "INSERT INTO member (id, household_id, name, name_key, role, password_hash, "
                    "tz, created_at) VALUES (:id, :h, :name, :key, 'adult', 'x', 'UTC', :made)"
                ),
                {
                    "id": member_id,
                    "h": household_id,
                    "name": name,
                    "key": name.lower(),
                    "made": made,
                },
            )
        # Things that belong to a member must come through the upgrade.
        connection.execute(
            text(
                "INSERT INTO auth_session (id, member_id, token_hash, expires_at) "
                "VALUES ('S1', 'M2', 'abc', '2027-01-01 00:00:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO board (id, household_id, owner_id, name, kind, visibility, "
                "created_at) VALUES ('B1', 'H1', 'M2', 'Groceries', 'kanban', 'household', "
                "'2026-11-30 10:00:00')"
            )
        )
        connection.execute(
            text("INSERT INTO board_share (board_id, member_id) VALUES ('B1', 'M3')")
        )

    upgrade(engine)

    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT id, name, role, color, look, accent, mode FROM member ORDER BY created_at")
        ).all()
        assert [tuple(r) for r in rows] == [
            (f"M{n}", f"Person {n}", "adult", colour, "paper", "green", "auto")
            for n, colour in enumerate(
                ["teal", "blue", "plum", "clay", "gold", "olive", "rose", "stone", "teal"], start=1
            )
        ]
        assert connection.execute(text("SELECT count(*) FROM auth_session")).scalar() == 1
        assert connection.execute(text("SELECT owner_id FROM board")).scalar() == "M2"
        assert connection.execute(text("SELECT member_id FROM board_share")).scalar() == "M3"
    # The new columns refuse what is not allowed, as the models say.
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("UPDATE member SET mode = 'night' WHERE id = 'M1'"))
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("UPDATE member SET color = 'purple' WHERE id = 'M1'"))
