from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from erelong import access, pictures
from erelong.api.schemas import (
    HouseholdOut,
    JoinCodeOut,
    JoinIn,
    MemberOut,
    MeOut,
    NewMemberIn,
    NewMemberOut,
    PasswordResetIn,
    PromoteIn,
)
from erelong.api.session import client_key, wait_problem
from erelong.auth import CurrentAdult, CurrentMember, Db, start_session
from erelong.config import Settings
from erelong.features import Features, require_feature
from erelong.models import MEMBER, AuthSession, Household, Invite, Member, name_key
from erelong.people import next_colour
from erelong.problems import Problem
from erelong.security import (
    hash_password,
    new_join_code,
    normalize_code,
    refund_if_busy,
    release,
    reserve,
    token_hash,
)
from erelong.timeutil import utcnow

router = APIRouter(prefix="/api/v1", tags=["household"])


def _join_hash(code: str) -> str:
    return token_hash(normalize_code(code))


def _issue_join_code(db: Db, request: Request, member: Member) -> JoinCodeOut:
    settings: Settings = request.app.state.settings
    code = new_join_code()
    expires = utcnow() + timedelta(days=settings.invite_days)
    db.execute(delete(Invite).where(Invite.member_id == member.id))
    db.add(Invite(member_id=member.id, code_hash=_join_hash(code), expires_at=expires))
    return JoinCodeOut(join_code=code, join_code_expires_at=expires)


def _pictures_on(request: Request) -> bool:
    features: Features = request.app.state.features
    return features.is_on("pictures")


def _get_member(db: Db, member_id: str) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        raise Problem(404, "not-found", "No such member.")
    return member


@router.get("/household")
def household(member: CurrentMember, db: Db) -> HouseholdOut:
    row = db.get_one(Household, member.household_id)
    return HouseholdOut(id=row.id, name=row.name)


@router.get("/members")
def members(request: Request, _member: CurrentMember, db: Db) -> list[MemberOut]:
    on = _pictures_on(request)
    rows = db.scalars(select(Member).order_by(Member.created_at, Member.id))
    return [MemberOut.of(row, pictures=on) for row in rows]


@router.post("/members", status_code=201)
def add_member(body: NewMemberIn, request: Request, adult: CurrentAdult, db: Db) -> NewMemberOut:
    """An adult adds someone. They get a join code to pass on; the new person picks their own
    password, so no adult ever knows it."""
    member = Member(
        household_id=adult.household_id,
        name=body.name,
        name_key=name_key(body.name),
        role=body.role,
        tz=body.tz,
        color=next_colour(db, adult.household_id),
    )
    db.add(member)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Problem(409, "name-taken", "Someone in the household already has that name.") from exc
    issued = _issue_join_code(db, request, member)
    db.commit()
    return NewMemberOut(
        member=MemberOut.of(member, pictures=_pictures_on(request)), **issued.model_dump()
    )


@router.post("/members/{member_id}/join-code")
def new_join_code_for(
    member_id: str, request: Request, _adult: CurrentAdult, db: Db
) -> JoinCodeOut:
    """A fresh join code for someone who has not joined yet. People who have a password are
    never reset from here: an adult could then sign in as them."""
    member = _get_member(db, member_id)
    if member.password_hash is not None:
        raise Problem(409, "already-joined", "That person has already joined.")
    issued = _issue_join_code(db, request, member)
    db.commit()
    return issued


@router.patch("/members/{member_id}")
def promote(
    member_id: str, body: PromoteIn, request: Request, _adult: CurrentAdult, db: Db
) -> MemberOut:
    member = _get_member(db, member_id)
    member.role = body.role
    db.commit()
    return MemberOut.of(member, pictures=_pictures_on(request))


@router.post(
    "/members/{member_id}/password",
    status_code=204,
    dependencies=[Depends(require_feature("password-reset"))],
)
def reset_password(
    member_id: str, body: PasswordResetIn, request: Request, adult: CurrentAdult, db: Db
) -> None:
    """An adult sets a new password for someone else, another adult included (ADR-018). All of
    that person's sign-ins end. The adult's own sign-in is not touched."""
    # Every call counts, with no way back: each one can cost an Argon2 hash.
    limit = [(request.app.state.password_throttle, f"reset|{adult.id}")]
    wait = reserve(limit)
    if wait:
        raise wait_problem(wait)
    target = _get_member(db, member_id)
    if target.id == adult.id:
        raise Problem(
            409,
            "use-change-password",
            "That is your own password.",
            "Change your own password from your account; it asks for the current one.",
        )
    if target.password_hash is None:
        raise Problem(
            409,
            "not-joined-yet",
            "That person has not joined yet.",
            "They choose their own password with a join code.",
        )
    with refund_if_busy(limit):
        target.password_hash = hash_password(body.new_password)
    db.execute(delete(AuthSession).where(AuthSession.member_id == target.id))
    db.commit()
    request.app.state.bus.close(target.id)


@router.delete("/members/{member_id}", status_code=204)
def remove_member(member_id: str, request: Request, _adult: CurrentAdult, db: Db) -> None:
    member = _get_member(db, member_id)
    if member.role != MEMBER:
        raise Problem(409, "cannot-remove-adult", "An adult cannot be removed.")
    db.execute(delete(AuthSession).where(AuthSession.member_id == member.id))
    db.execute(delete(Invite).where(Invite.member_id == member.id))
    access.release_boards_of(db, member)  # hand on or delete their boards, first
    db.delete(member)
    db.commit()
    pictures.delete(request.app.state.settings, member_id)  # their picture goes with them (ADR-016)
    request.app.state.bus.close(member_id)


@router.post("/join")
def join(body: JoinIn, request: Request, response: Response, db: Db) -> MeOut:
    """Use a join code: choose a password and be signed in."""
    limit = [(request.app.state.address_throttle, f"join|{client_key(request)}")]
    wait = reserve(limit)
    if wait:
        raise wait_problem(wait)
    invite = db.scalar(select(Invite).where(Invite.code_hash == _join_hash(body.code)))
    if invite is None or invite.expires_at <= utcnow():
        raise Problem(403, "bad-join-code", "That join code is not right, or it has run out.")
    # Deleting the invite is what spends it: of two requests with the same code, one finds it gone.
    spent = db.execute(delete(Invite).where(Invite.id == invite.id))
    member = db.get_one(Member, invite.member_id)
    if spent.rowcount != 1 or member.password_hash is not None:  # type: ignore[attr-defined]
        db.rollback()
        raise Problem(403, "bad-join-code", "That join code is not right, or it has run out.")
    member.password_hash = hash_password(body.password)
    release(limit)
    start_session(db, member, request, response)
    db.commit()
    row = db.get_one(Household, member.household_id)
    return MeOut.of(member, row, pictures=_pictures_on(request))
