"""Sessions and the dependencies that guard routes."""

from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from erelong.config import Settings
from erelong.models import ADULT, AuthSession, Member
from erelong.problems import Problem
from erelong.security import new_token, token_hash
from erelong.timeutil import utcnow

COOKIE = "erelong_session"


def get_db(request: Request):  # type: ignore[no-untyped-def]  # a generator dependency
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session


Db = Annotated[Session, Depends(get_db)]


def is_https(request: Request, settings: Settings) -> bool:
    if settings.cookie_secure == "true":
        return True
    if settings.cookie_secure == "false":
        return False
    return request.url.scheme == "https"


def start_session(db: Session, member: Member, request: Request, response: Response) -> None:
    settings: Settings = request.app.state.settings
    token = new_token()
    lifetime = timedelta(days=settings.session_days)
    # Rounded up to midnight UTC, so the expiry does not tell when the person signed in.
    midnight = (utcnow() + lifetime).replace(hour=0, minute=0, second=0, microsecond=0)
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= utcnow()))  # old logins go
    db.add(
        AuthSession(
            member_id=member.id,
            token_hash=token_hash(token),
            expires_at=midnight + timedelta(days=1),
        )
    )
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        secure=is_https(request, settings),
        samesite="lax",
        path="/",
    )


def swap_password(db: Session, member: Member, old_hash: str | None, new_hash: str) -> bool:
    """Sets the password only if it is still the one the caller checked. A try that passed its
    check before an adult's reset therefore cannot undo the reset, and a sign-in that checked the
    old password cannot start a session after it. Pass the same hash twice to ask "still
    unchanged?"; the write also holds the row until the commit, so a reset cannot slip in."""
    result = db.execute(
        update(Member)
        .where(Member.id == member.id, Member.password_hash == old_hash)
        .values(password_hash=new_hash)
    )
    changed: int = result.rowcount  # type: ignore[attr-defined]
    return changed == 1


def end_session(db: Session, token: str | None, response: Response) -> None:
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash(token)))
    response.delete_cookie(COOKIE, path="/")


def member_for_token(db: Session, token: str | None) -> Member | None:
    if not token:
        return None
    now = utcnow()
    row = db.execute(
        select(Member, AuthSession)
        .join(AuthSession, AuthSession.member_id == Member.id)
        .where(AuthSession.token_hash == token_hash(token))
    ).first()
    if row is None:
        return None
    member, session = row
    if session.expires_at <= now:
        db.execute(delete(AuthSession).where(AuthSession.id == session.id))
        db.commit()
        return None
    return member


def current_member(request: Request, db: Db) -> Member:
    member = member_for_token(db, request.cookies.get(COOKIE))
    if member is None:
        raise Problem(401, "not-signed-in", "Please sign in.")
    return member


CurrentMember = Annotated[Member, Depends(current_member)]


def current_adult(member: CurrentMember) -> Member:
    if member.role != ADULT:
        raise Problem(403, "adults-only", "Only an adult can do that.")
    return member


CurrentAdult = Annotated[Member, Depends(current_adult)]
