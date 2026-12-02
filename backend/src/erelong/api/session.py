from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, select

from erelong.api.schemas import (
    Appearance,
    ColorIn,
    LoginIn,
    MemberOut,
    MeOut,
    PasswordChangeIn,
)
from erelong.auth import COOKIE, CurrentMember, Db, end_session, start_session, swap_password
from erelong.features import require_feature
from erelong.models import AuthSession, Household, Member, name_key
from erelong.problems import Problem
from erelong.security import (
    hash_password,
    refund_if_busy,
    release,
    reserve,
    token_hash,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

BAD_LOGIN = Problem(401, "bad-login", "That name and password do not match.")


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _pictures_on(request: Request) -> bool:
    return bool(request.app.state.features.is_on("pictures"))


def _me(request: Request, db: Db, member: Member) -> MeOut:
    household = db.get_one(Household, member.household_id)
    return MeOut.of(member, household, pictures=_pictures_on(request))


def wait_problem(seconds: int) -> Problem:
    return Problem(
        429,
        "too-many-tries",
        "Too many tries. Please wait a little and try again.",
        headers={"Retry-After": str(seconds)},
    )


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Db) -> MeOut:
    state = request.app.state
    name, address = name_key(body.name), client_key(request)
    pair = (state.pair_throttle, f"{name}|{address}")
    by_name = (state.name_throttle, name)
    by_address = (state.address_throttle, address)
    # The try is counted before the slow password check, so a burst of simultaneous tries cannot all
    # get past the limit; a good login takes its count back.
    wait = reserve([pair, by_name, by_address])
    if wait:
        raise wait_problem(wait)
    member = db.scalar(select(Member).where(Member.name_key == name))
    # A name with no account, or a member who has not joined yet, still costs one password check.
    with refund_if_busy([pair, by_name, by_address]):
        known = verify_password(body.password, member.password_hash if member else None)
    if not known or not member:
        raise BAD_LOGIN
    # A reset made while the password was being checked must not leave this sign-in standing.
    if not swap_password(db, member, member.password_hash, member.password_hash or ""):
        raise BAD_LOGIN
    release([by_name, by_address])
    pair[0].reset(pair[1])
    start_session(db, member, request, response)
    db.commit()
    return _me(request, db, member)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Db) -> None:
    token = request.cookies.get(COOKIE)
    owner = db.scalar(
        select(AuthSession.member_id).where(AuthSession.token_hash == token_hash(token or ""))
    )
    end_session(db, token, response)
    db.commit()
    if token and owner:
        request.app.state.bus.close(owner, only_token=token_hash(token))


@router.get("/me")
def me(request: Request, member: CurrentMember, db: Db) -> MeOut:
    return _me(request, db, member)


@router.put("/me/appearance", dependencies=[Depends(require_feature("appearance"))])
def set_appearance(body: Appearance, member: CurrentMember, db: Db) -> Appearance:
    """Your own look. It is stored per person and shown to no one else."""
    member.look, member.accent, member.mode = body.look, body.accent, body.mode
    db.commit()
    return Appearance.of(member)


@router.put("/me/color", dependencies=[Depends(require_feature("appearance"))])
def set_color(body: ColorIn, request: Request, member: CurrentMember, db: Db) -> MemberOut:
    """The colour beside your initial. Two people may choose the same one."""
    member.color = body.color
    db.commit()
    return MemberOut.of(member, pictures=_pictures_on(request))


@router.post("/password", status_code=204)
def change_password(
    body: PasswordChangeIn, request: Request, member: CurrentMember, db: Db
) -> None:
    limit = [(request.app.state.password_throttle, member.id)]
    wait = reserve(limit)
    if wait:
        raise wait_problem(wait)
    checked = member.password_hash
    with refund_if_busy(limit):
        right = verify_password(body.current_password, checked)
    if not right:
        raise Problem(403, "wrong-password", "That is not your current password.")
    release(limit)
    if not swap_password(db, member, checked, hash_password(body.new_password)):
        # An adult set a new password while this was being checked; theirs stands.
        raise Problem(409, "password-changed", "Your password was changed. Please sign in again.")
    # Every other login ends; this one carries on.
    current = token_hash(request.cookies[COOKIE])
    db.execute(
        delete(AuthSession).where(
            AuthSession.member_id == member.id, AuthSession.token_hash != current
        )
    )
    db.commit()
    request.app.state.bus.close(member.id, keep_token=current)
