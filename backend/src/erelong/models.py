"""The tables: the household, its members, their login sessions and join codes (M0), and from M1
the boards, columns, cards and checklists."""

from datetime import datetime
from secrets import token_hex
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from erelong.db import Base, UTCDateTime
from erelong.ids import new_id
from erelong.timeutil import utcnow

ADULT = "adult"
MEMBER = "member"

# Who can see a board (ADR-010, M1): everyone in the household, only its owner, or the owner and the
# members it is shared with.
HOUSEHOLD = "household"
PRIVATE = "private"
SHARED = "shared"
VISIBILITIES = (HOUSEHOLD, PRIVATE, SHARED)
# A board's kind is its default view: columns of cards, or one checklist (v0.3 A2).
KANBAN = "kanban"
LISTS = "lists"
BOARD_KINDS = (KANBAN, LISTS)
TASK = "task"
TRIP = "trip"
CARD_TYPES = (TASK, TRIP)
OPEN = "open"
DONE = "done"

# A person's colour, and their own look (ADR-024). COLOURS is the order colours are given out in.
COLOURS = ("teal", "blue", "plum", "clay", "gold", "olive", "rose", "stone")
LOOKS = ("paper", "stone", "plain")
ACCENTS = ("green", "blue", "plum", "graphite")
MODES = ("light", "dark", "auto")
DEFAULT_LOOK, DEFAULT_ACCENT, DEFAULT_MODE = LOOKS[0], ACCENTS[0], MODES[2]


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def name_key(name: str) -> str:
    """Names are unique and looked up case-insensitively, with the spaces squeezed."""
    return " ".join(name.split()).casefold()


class Household(Base):
    __tablename__ = "household"
    __table_args__ = (CheckConstraint("slot = 1", name="one_household"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    # One install holds one household; this fixed value, with its unique index, enforces it.
    slot: Mapped[int] = mapped_column(Integer, unique=True, default=1)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    members: Mapped[list[Member]] = relationship(back_populates="household")


class Member(Base):
    __tablename__ = "member"
    __table_args__ = (
        CheckConstraint("role IN ('adult', 'member')", name="role"),
        CheckConstraint(_one_of("color", COLOURS), name="color"),
        CheckConstraint(_one_of("look", LOOKS), name="look"),
        CheckConstraint(_one_of("accent", ACCENTS), name="accent"),
        CheckConstraint(_one_of("mode", MODES), name="mode"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    household_id: Mapped[str] = mapped_column(ForeignKey("household.id"))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(100), unique=True)
    role: Mapped[str] = mapped_column(String(10), default=MEMBER)
    # Empty until the person accepts their join code and picks a password.
    password_hash: Mapped[str | None] = mapped_column(String(255), default=None)
    tz: Mapped[str] = mapped_column(String(64), default="UTC")
    # The colour shown beside the person's initial; everyone in the household sees it. It is given
    # when the member is made (people.py) and the person can change it.
    color: Mapped[str] = mapped_column(String(10), default=COLOURS[0], server_default=COLOURS[0])
    # The person's own look: private to them, never sent in the member list (ADR-024).
    look: Mapped[str] = mapped_column(String(10), default=DEFAULT_LOOK, server_default=DEFAULT_LOOK)
    accent: Mapped[str] = mapped_column(
        String(10), default=DEFAULT_ACCENT, server_default=DEFAULT_ACCENT
    )
    mode: Mapped[str] = mapped_column(String(10), default=DEFAULT_MODE, server_default=DEFAULT_MODE)
    # Empty when the person has no picture; otherwise a random stamp that changes with each new
    # picture and goes in its address, so a change shows at once. The picture itself is a file in
    # the data folder, not in the database (pictures.py).
    picture_stamp: Mapped[str | None] = mapped_column(String(16), default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    household: Mapped[Household] = relationship(back_populates="members")


class AuthSession(Base):
    """A login. Only a hash of the cookie's token is stored. It keeps no sign-in time and no
    last-seen time (P2); the expiry is rounded to a whole day so it does not give the time away."""

    __tablename__ = "auth_session"

    # Random, not a ULID: a ULID would carry the moment of sign-in in its first characters.
    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=lambda: token_hex(13))
    member_id: Mapped[str] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Invite(Base):
    """A one-time join code for a member who has no password yet. Only its hash is stored."""

    __tablename__ = "invite"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    member_id: Mapped[str] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Board(Base):
    __tablename__ = "board"
    __table_args__ = (
        CheckConstraint("kind IN ('kanban', 'lists')", name="kind"),
        CheckConstraint("visibility IN ('household', 'private', 'shared')", name="visibility"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    household_id: Mapped[str] = mapped_column(ForeignKey("household.id"), index=True)
    # Never empty: when a member is removed their boards are handed on or deleted (access.py).
    owner_id: Mapped[str] = mapped_column(ForeignKey("member.id"))
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(10), default=KANBAN)
    visibility: Mapped[str] = mapped_column(String(10), default=HOUSEHOLD)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class BoardShare(Base):
    """A member a 'shared' board is shared with. The owner is not listed (always sees it)."""

    __tablename__ = "board_share"

    board_id: Mapped[str] = mapped_column(
        ForeignKey("board.id", ondelete="CASCADE"), primary_key=True
    )
    member_id: Mapped[str] = mapped_column(
        ForeignKey("member.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class BoardPref(Base):
    """One member's own settings for one board: which view they use, and 'hide for me'."""

    __tablename__ = "board_pref"
    __table_args__ = (CheckConstraint("view IN ('cards', 'checklist')", name="view"),)

    board_id: Mapped[str] = mapped_column(
        ForeignKey("board.id", ondelete="CASCADE"), primary_key=True
    )
    member_id: Mapped[str] = mapped_column(
        ForeignKey("member.id", ondelete="CASCADE"), primary_key=True
    )
    # None means the board's own kind decides.
    view: Mapped[str | None] = mapped_column(String(10), default=None)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class BoardColumn(Base):
    __tablename__ = "board_column"
    __table_args__ = (
        # At most one 'done' column per board: moving a card into it ticks the card (v0.3 A2).
        Index(
            "uq_board_column_done",
            "board_id",
            unique=True,
            sqlite_where=text("is_done"),
            postgresql_where=text("is_done"),
        ),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    board_id: Mapped[str] = mapped_column(ForeignKey("board.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(Integer)
    is_done: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Card(Base):
    __tablename__ = "card"
    __table_args__ = (
        CheckConstraint("type IN ('task', 'trip')", name="type"),
        CheckConstraint("status IN ('open', 'done')", name="status"),
        Index("ix_card_board_id_status", "board_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    board_id: Mapped[str] = mapped_column(ForeignKey("board.id", ondelete="CASCADE"))
    column_id: Mapped[str] = mapped_column(ForeignKey("board_column.id"), index=True)
    type: Mapped[str] = mapped_column(String(10), default=TASK)
    # Title and description in one replaceable envelope, so ciphertext can replace it later
    # (spec v0.2 section 5.1, 5.5).
    content: Mapped[dict[str, Any]] = mapped_column(JSON)
    content_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    position: Mapped[int] = mapped_column(Integer)
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    # Stored and returned by the API, shown by no screen (ADR-009).
    labels: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(10), default=OPEN)
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    created_by: Mapped[str | None] = mapped_column(
        ForeignKey("member.id", ondelete="SET NULL"), default=None
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class CardAssignee(Base):
    __tablename__ = "card_assignee"

    card_id: Mapped[str] = mapped_column(
        ForeignKey("card.id", ondelete="CASCADE"), primary_key=True
    )
    member_id: Mapped[str] = mapped_column(
        ForeignKey("member.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class CardHide(Base):
    """'Hide for me': the card is tucked away on this member's screens only."""

    __tablename__ = "card_hide"

    card_id: Mapped[str] = mapped_column(
        ForeignKey("card.id", ondelete="CASCADE"), primary_key=True
    )
    member_id: Mapped[str] = mapped_column(
        ForeignKey("member.id", ondelete="CASCADE"), primary_key=True
    )


class ChecklistItem(Base):
    __tablename__ = "checklist_item"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    card_id: Mapped[str] = mapped_column(ForeignKey("card.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    checked: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    position: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
