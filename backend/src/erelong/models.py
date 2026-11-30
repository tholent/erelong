"""The M0 tables: the household, its members, their login sessions, and join codes."""

from datetime import datetime
from secrets import token_hex

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from erelong.db import Base, UTCDateTime
from erelong.ids import new_id
from erelong.timeutil import utcnow

ADULT = "adult"
MEMBER = "member"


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
    __table_args__ = (CheckConstraint("role IN ('adult', 'member')", name="role"),)

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    household_id: Mapped[str] = mapped_column(ForeignKey("household.id"))
    name: Mapped[str] = mapped_column(String(100))
    name_key: Mapped[str] = mapped_column(String(100), unique=True)
    role: Mapped[str] = mapped_column(String(10), default=MEMBER)
    # Empty until the person accepts their join code and picks a password.
    password_hash: Mapped[str | None] = mapped_column(String(255), default=None)
    tz: Mapped[str] = mapped_column(String(64), default="UTC")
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
