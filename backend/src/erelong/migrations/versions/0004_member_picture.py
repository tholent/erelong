"""a stamp for each member's profile picture (ADR-024)

Revision ID: 0004
Revises: 0003

One nullable column is added in place; null means no picture. The picture files themselves live in
the ``pictures`` folder of the data volume, not in the database. As in 0003, SQLite's
table-rebuilding "batch" way is not used on purpose: it would drop and re-make the member table, and
with foreign keys on that would delete everything that belongs to a member. Existing members keep
every row and have no picture.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        op.execute("ALTER TABLE member ADD COLUMN picture_stamp VARCHAR(16)")
    else:
        op.add_column("member", sa.Column("picture_stamp", sa.String(length=16), nullable=True))


def downgrade() -> None:
    raise NotImplementedError("erelong migrations only go forward (ADR-017)")
