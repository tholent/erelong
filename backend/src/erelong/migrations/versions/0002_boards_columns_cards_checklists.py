"""boards, columns, cards, checklists

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "board",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("household_id", sa.String(length=26), nullable=False),
        sa.Column("owner_id", sa.String(length=26), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("visibility", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('kanban', 'lists')", name=op.f("ck_board_kind")),
        sa.CheckConstraint(
            "visibility IN ('household', 'private', 'shared')", name=op.f("ck_board_visibility")
        ),
        sa.ForeignKeyConstraint(
            ["household_id"], ["household.id"], name=op.f("fk_board_household_id_household")
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["member.id"], name=op.f("fk_board_owner_id_member")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_board")),
    )
    with op.batch_alter_table("board", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_board_household_id"), ["household_id"], unique=False)

    op.create_table(
        "board_column",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("board_id", sa.String(length=26), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_done", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(
            ["board_id"],
            ["board.id"],
            name=op.f("fk_board_column_board_id_board"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_board_column")),
    )
    with op.batch_alter_table("board_column", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_board_column_board_id"), ["board_id"], unique=False)
        batch_op.create_index(
            "uq_board_column_done",
            ["board_id"],
            unique=True,
            sqlite_where=sa.text("is_done"),
            postgresql_where=sa.text("is_done"),
        )

    op.create_table(
        "board_pref",
        sa.Column("board_id", sa.String(length=26), nullable=False),
        sa.Column("member_id", sa.String(length=26), nullable=False),
        sa.Column("view", sa.String(length=10), nullable=True),
        sa.Column("hidden", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.CheckConstraint("view IN ('cards', 'checklist')", name=op.f("ck_board_pref_view")),
        sa.ForeignKeyConstraint(
            ["board_id"],
            ["board.id"],
            name=op.f("fk_board_pref_board_id_board"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["member.id"],
            name=op.f("fk_board_pref_member_id_member"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("board_id", "member_id", name=op.f("pk_board_pref")),
    )
    op.create_table(
        "board_share",
        sa.Column("board_id", sa.String(length=26), nullable=False),
        sa.Column("member_id", sa.String(length=26), nullable=False),
        sa.ForeignKeyConstraint(
            ["board_id"],
            ["board.id"],
            name=op.f("fk_board_share_board_id_board"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["member.id"],
            name=op.f("fk_board_share_member_id_member"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("board_id", "member_id", name=op.f("pk_board_share")),
    )
    with op.batch_alter_table("board_share", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_board_share_member_id"), ["member_id"], unique=False)

    op.create_table(
        "card",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("board_id", sa.String(length=26), nullable=False),
        sa.Column("column_id", sa.String(length=26), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("content_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("labels", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(length=26), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('open', 'done')", name=op.f("ck_card_status")),
        sa.CheckConstraint("type IN ('task', 'trip')", name=op.f("ck_card_type")),
        sa.ForeignKeyConstraint(
            ["board_id"], ["board.id"], name=op.f("fk_card_board_id_board"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["column_id"], ["board_column.id"], name=op.f("fk_card_column_id_board_column")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["member.id"],
            name=op.f("fk_card_created_by_member"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card")),
    )
    with op.batch_alter_table("card", schema=None) as batch_op:
        batch_op.create_index("ix_card_board_id_status", ["board_id", "status"], unique=False)
        batch_op.create_index(batch_op.f("ix_card_column_id"), ["column_id"], unique=False)

    op.create_table(
        "card_assignee",
        sa.Column("card_id", sa.String(length=26), nullable=False),
        sa.Column("member_id", sa.String(length=26), nullable=False),
        sa.ForeignKeyConstraint(
            ["card_id"], ["card.id"], name=op.f("fk_card_assignee_card_id_card"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["member.id"],
            name=op.f("fk_card_assignee_member_id_member"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("card_id", "member_id", name=op.f("pk_card_assignee")),
    )
    with op.batch_alter_table("card_assignee", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_card_assignee_member_id"), ["member_id"], unique=False)

    op.create_table(
        "card_hide",
        sa.Column("card_id", sa.String(length=26), nullable=False),
        sa.Column("member_id", sa.String(length=26), nullable=False),
        sa.ForeignKeyConstraint(
            ["card_id"], ["card.id"], name=op.f("fk_card_hide_card_id_card"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["member.id"],
            name=op.f("fk_card_hide_member_id_member"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("card_id", "member_id", name=op.f("pk_card_hide")),
    )
    op.create_table(
        "checklist_item",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("card_id", sa.String(length=26), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("checked", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["card_id"],
            ["card.id"],
            name=op.f("fk_checklist_item_card_id_card"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checklist_item")),
    )
    with op.batch_alter_table("checklist_item", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_checklist_item_card_id"), ["card_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("checklist_item", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_checklist_item_card_id"))

    op.drop_table("checklist_item")
    op.drop_table("card_hide")
    with op.batch_alter_table("card_assignee", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_card_assignee_member_id"))

    op.drop_table("card_assignee")
    with op.batch_alter_table("card", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_card_column_id"))
        batch_op.drop_index("ix_card_board_id_status")

    op.drop_table("card")
    with op.batch_alter_table("board_share", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_board_share_member_id"))

    op.drop_table("board_share")
    op.drop_table("board_pref")
    with op.batch_alter_table("board_column", schema=None) as batch_op:
        batch_op.drop_index(
            "uq_board_column_done",
            sqlite_where=sa.text("is_done"),
            postgresql_where=sa.text("is_done"),
        )
        batch_op.drop_index(batch_op.f("ix_board_column_board_id"))

    op.drop_table("board_column")
    with op.batch_alter_table("board", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_board_household_id"))

    op.drop_table("board")
