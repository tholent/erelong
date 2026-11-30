from fastapi import APIRouter, Request, Response
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError

from erelong.api.schemas import HouseholdOut, MemberOut, MeOut, SetupIn, SetupStatus
from erelong.api.session import client_key, wait_problem
from erelong.auth import Db, start_session
from erelong.models import ADULT, Household, Member, name_key
from erelong.problems import Problem
from erelong.security import SetupCode, hash_password, release, reserve

router = APIRouter(prefix="/api/v1/setup", tags=["setup"])


def _household_exists(db: Db) -> bool:
    return bool(db.scalar(select(exists().where(Household.id.is_not(None)))))


@router.get("/status")
def setup_status(db: Db) -> SetupStatus:
    return SetupStatus(needs_setup=not _household_exists(db))


@router.post("", status_code=201)
def setup(body: SetupIn, request: Request, response: Response, db: Db) -> MeOut:
    """Make the household and its first adult. Needs the setup code from the server's log."""
    code: SetupCode = request.app.state.setup_code
    # The household check comes first, so once setup is done nothing about the code is learned.
    if _household_exists(db):
        raise Problem(409, "setup-done", "This erelong is already set up.")
    # Wrong guesses are held against the address that made them, not against the code, so a
    # stranger cannot use the owner's code up.
    limit = [(request.app.state.address_throttle, f"setup|{client_key(request)}")]
    wait = reserve(limit)
    if wait:
        raise wait_problem(wait)
    if not code.check(body.code):
        raise Problem(
            403,
            "wrong-setup-code",
            "That setup code is not right.",
            "Look in the server's log for the code it printed.",
        )
    release(limit)
    household = Household(name=body.household_name)
    member = Member(
        household=household,
        name=body.name,
        name_key=name_key(body.name),
        role=ADULT,
        password_hash=hash_password(body.password),
        tz=body.tz,
    )
    db.add_all([household, member])
    try:
        db.flush()
    except IntegrityError as exc:  # someone else finished setup a moment ago
        db.rollback()
        raise Problem(409, "setup-done", "This erelong is already set up.") from exc
    start_session(db, member, request, response)
    db.commit()
    code.retire()
    return MeOut(
        member=MemberOut.of(member), household=HouseholdOut(id=household.id, name=household.name)
    )
