from fastapi import APIRouter, Request, Response
from sqlalchemy import delete, select

from erelong.api.schemas import HouseholdOut, LoginIn, MemberOut, MeOut, PasswordChangeIn
from erelong.auth import COOKIE, CurrentMember, Db, end_session, start_session
from erelong.models import AuthSession, Household, Member, name_key
from erelong.problems import Problem
from erelong.security import Throttle, hash_password, token_hash, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

BAD_LOGIN = Problem(401, "bad-login", "That name and password do not match.")


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _me(db: Db, member: Member) -> MeOut:
    household = db.get_one(Household, member.household_id)
    return MeOut(
        member=MemberOut.of(member), household=HouseholdOut(id=household.id, name=household.name)
    )


def wait_problem(seconds: int) -> Problem:
    return Problem(
        429,
        "too-many-tries",
        "Too many tries. Please wait a little and try again.",
        headers={"Retry-After": str(seconds)},
    )


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Db) -> MeOut:
    by_name: Throttle = request.app.state.login_throttle
    by_address: Throttle = request.app.state.address_throttle
    name, address = name_key(body.name), client_key(request)
    wait = max(by_name.retry_after(name), by_address.retry_after(address))
    if wait:
        raise wait_problem(wait)
    member = db.scalar(select(Member).where(Member.name_key == name_key(body.name)))
    # A name with no account, or a member who has not joined yet, still costs one password check.
    ok = verify_password(body.password, member.password_hash if member else None)
    if not ok or member is None:
        by_name.fail(name)
        by_address.fail(address)
        raise BAD_LOGIN
    by_name.reset(name)
    start_session(db, member, request, response)
    db.commit()
    return _me(db, member)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Db) -> None:
    end_session(db, request.cookies.get(COOKIE), response)
    db.commit()


@router.get("/me")
def me(member: CurrentMember, db: Db) -> MeOut:
    return _me(db, member)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordChangeIn, request: Request, member: CurrentMember, db: Db
) -> None:
    throttle: Throttle = request.app.state.login_throttle
    key = f"password:{member.id}"
    wait = throttle.retry_after(key)
    if wait:
        raise wait_problem(wait)
    if not verify_password(body.current_password, member.password_hash):
        throttle.fail(key)
        raise Problem(403, "wrong-password", "That is not your current password.")
    throttle.reset(key)
    member.password_hash = hash_password(body.new_password)
    # Every other login ends; this one carries on.
    current = token_hash(request.cookies[COOKIE])
    db.execute(
        delete(AuthSession).where(
            AuthSession.member_id == member.id, AuthSession.token_hash != current
        )
    )
    db.commit()
