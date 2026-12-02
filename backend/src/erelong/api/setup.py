from fastapi import APIRouter, Request, Response
from sqlalchemy import delete, exists, select
from sqlalchemy.exc import IntegrityError

from erelong.api.schemas import (
    MeOut,
    RecoverIn,
    SetupIn,
    SetupStatus,
)
from erelong.api.session import client_key, wait_problem
from erelong.auth import Db, start_session
from erelong.models import ADULT, COLOURS, AuthSession, Household, Member, name_key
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
        color=COLOURS[0],  # the first person in a new household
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
    return MeOut.of(member, household, pictures=bool(request.app.state.features.is_on("pictures")))


@router.post("/recover", status_code=204)
def recover(body: RecoverIn, request: Request, db: Db) -> None:
    """Set a new password for an adult, with the new setup code the server printed because
    ERELONG_NEW_SETUP_CODE was set (ADR-018). Not behind a feature switch: that setting is its
    switch. With no such code, every try fails the same way a wrong code does."""
    code: SetupCode = request.app.state.recovery_code
    # Guesses are held against the address, exactly as for the first setup code.
    limit = [(request.app.state.address_throttle, f"recover|{client_key(request)}")]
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
    adult = db.scalar(select(Member).where(Member.name_key == name_key(body.name)))
    if adult is None or adult.role != ADULT or adult.password_hash is None:
        # The code is not spent: a typo in the name should not cost the owner a restart.
        raise Problem(422, "not-an-adult", "That name is not an adult who has joined.")
    # Taken in one step, so two requests sent together cannot both spend it.
    taken = code.claim(body.code)
    if taken is None:
        raise Problem(
            403,
            "wrong-setup-code",
            "That setup code is not right.",
            "Look in the server's log for the code it printed.",
        )
    try:
        adult.password_hash = hash_password(body.new_password)
    except Problem:  # the server was busy: the code is still good
        code.reinstate(taken)
        raise
    db.execute(delete(AuthSession).where(AuthSession.member_id == adult.id))
    db.commit()
    request.app.state.bus.close(adult.id)
    # Wrong tries made before this must not keep them out of the sign-in they now need.
    request.app.state.pair_throttle.reset(f"{adult.name_key}|{client_key(request)}")
