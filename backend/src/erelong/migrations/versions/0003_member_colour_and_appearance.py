"""each member's colour and private appearance (ADR-024)

Revision ID: 0003
Revises: 0002

The four columns are added in place. SQLite's table-rebuilding "batch" way is not used on purpose:
it drops and re-makes the member table, and with foreign keys on that would delete everything that
belongs to a member (sign-ins, join codes, shares, assignments). Existing members keep their rows
and are given a colour, in the order they were made, per household.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Copied here, not imported: a migration describes the database as it was when it ran.
COLOURS = ("teal", "blue", "plum", "clay", "gold", "olive", "rose", "stone")
COLUMNS = (
    ("color", COLOURS, "teal"),
    ("look", ("paper", "stone", "plain"), "paper"),
    ("accent", ("green", "blue", "plum", "graphite"), "green"),
    ("mode", ("light", "dark", "auto"), "auto"),
)


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    sqlite = op.get_bind().dialect.name == "sqlite"
    for name, values, default in COLUMNS:
        check = _one_of(name, values)
        constraint = f"ck_member_{name}"
        if sqlite:
            # ALTER TABLE ADD COLUMN takes the check in the column's own definition.
            op.execute(
                f"ALTER TABLE member ADD COLUMN {name} VARCHAR(10) NOT NULL DEFAULT '{default}' "
                f"CONSTRAINT {constraint} CHECK ({check})"
            )
        else:
            op.add_column(
                "member",
                sa.Column(name, sa.String(length=10), server_default=default, nullable=False),
            )
            op.create_check_constraint(op.f(constraint), "member", check)

    # People who were already here get the colours in the order they joined, per household.
    members = op.get_bind().execute(
        sa.text("SELECT id, household_id FROM member ORDER BY household_id, created_at, id")
    )
    seen: dict[str, int] = {}
    for member_id, household_id in members.fetchall():
        position = seen.get(household_id, 0)
        seen[household_id] = position + 1
        op.execute(
            sa.text("UPDATE member SET color = :color WHERE id = :id").bindparams(
                color=COLOURS[position % len(COLOURS)], id=member_id
            )
        )


def downgrade() -> None:
    raise NotImplementedError("erelong migrations only go forward (ADR-017)")
