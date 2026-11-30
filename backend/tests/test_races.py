"""Things that happen at the same moment: a reset must stand against a password check already in
flight, a recovery code is spent once, and a live event goes to who can see the board now."""

import threading
import time
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from erelong import access, security
from erelong.api import session as session_api
from erelong.models import Board
from tests.conftest import (
    PASSWORD,
    Server,
    add_member,
    join,
    my_id,
    new_client,
    seed_board,
    seed_card,
    sign_up,
)

NEW = "a brand new long password"
INTRUDER = "intruder keeps this one"


def _pause_after_check(
    monkeypatch: pytest.MonkeyPatch, module: Any, name: str
) -> tuple[threading.Event, threading.Event]:
    """Makes the named check in ``module`` wait once it has passed, so a test can act in the gap."""
    original = getattr(module, name)
    reached, go_on = threading.Event(), threading.Event()

    def slow(*args: Any) -> Any:
        result = original(*args)
        reached.set()
        go_on.wait(10)
        return result

    monkeypatch.setattr(module, name, slow)
    return reached, go_on


def test_a_password_change_already_in_flight_cannot_undo_an_adults_reset(
    family: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    quinn, intruder = sign_up(family, "Quinn")
    reached, go_on = _pause_after_check(monkeypatch, session_api, "verify_password")
    out: dict[str, int] = {}

    def change() -> None:
        out["status"] = intruder.post(
            "/api/v1/auth/password", json={"current_password": PASSWORD, "new_password": INTRUDER}
        ).status_code

    thread = threading.Thread(target=change)
    thread.start()
    assert reached.wait(10)
    monkeypatch.undo()  # the reset itself must not wait
    reset = family.client.post(f"/api/v1/members/{quinn}/password", json={"new_password": NEW})
    assert reset.status_code == 204
    go_on.set()
    thread.join(15)

    assert out["status"] == 409  # "your password was changed"; the reset stands
    login = {"name": "Quinn", "password": NEW}
    assert new_client(family).post("/api/v1/auth/login", json=login).status_code == 200
    login = {"name": "Quinn", "password": INTRUDER}
    assert new_client(family).post("/api/v1/auth/login", json=login).status_code == 401


def test_a_sign_in_that_checked_the_old_password_does_not_outlive_a_reset(
    family: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    quinn, _ = sign_up(family, "Quinn")
    reached, go_on = _pause_after_check(monkeypatch, session_api, "verify_password")
    attacker = new_client(family)
    out: dict[str, int] = {}

    def login() -> None:
        out["status"] = attacker.post(
            "/api/v1/auth/login", json={"name": "Quinn", "password": PASSWORD}
        ).status_code

    thread = threading.Thread(target=login)
    thread.start()
    assert reached.wait(10)
    monkeypatch.undo()
    reset = family.client.post(f"/api/v1/members/{quinn}/password", json={"new_password": NEW})
    assert reset.status_code == 204
    go_on.set()
    thread.join(15)

    assert out["status"] == 401
    assert attacker.get("/api/v1/auth/me").status_code == 401


def test_a_recovery_code_is_spent_by_the_first_of_two_requests_sent_together(
    make_server: Callable[..., Server], monkeypatch: pytest.MonkeyPatch
) -> None:
    first = make_server()
    setup = {"household_name": "The Test House", "name": "Robin", "password": PASSWORD}
    assert first.client.post("/api/v1/setup", json={**setup, "code": first.code}).status_code == 201
    _, code = add_member(first, "Sam", "adult")
    join(first, code)
    on = make_server(new_setup_code=True)
    recovery = on.recovery_code
    original = security.hash_password

    def slow_hash(password: str) -> str:
        time.sleep(0.5)  # long enough for the other request to reach the code
        return original(password)

    monkeypatch.setattr("erelong.api.setup.hash_password", slow_hash)
    out: dict[str, int] = {}

    def recover(name: str) -> None:
        body = {"code": recovery, "name": name, "new_password": NEW}
        out[name] = new_client(on).post("/api/v1/setup/recover", json=body).status_code

    threads = [threading.Thread(target=recover, args=(name,)) for name in ("Robin", "Sam")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(15)
    assert sorted(out.values()) == [204, 403]  # one spends it; the other finds it gone


def test_a_recovery_code_runs_out_after_its_lifetime() -> None:
    now = [1000.0]
    codes: list[str] = []
    code = security.SetupCode(emit=codes.append, lifetime=3600, clock=lambda: now[0])
    code.issue()
    assert code.check(codes[0])
    now[0] += 3599
    assert code.check(codes[0])
    now[0] += 2
    assert not code.check(codes[0])
    assert code.claim(codes[0]) is None
    assert not code.active


def test_a_claimed_code_can_be_put_back_when_the_work_fails() -> None:
    codes: list[str] = []
    code = security.SetupCode(emit=codes.append)
    code.issue()
    taken = code.claim(codes[0])
    assert taken is not None
    assert code.claim(codes[0]) is None  # gone while it is held
    code.reinstate(taken)
    assert code.check(codes[0])


def test_an_event_goes_to_who_can_see_the_board_when_it_is_sent_not_when_the_request_began(
    family: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    robin = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    sam, sam_client = sign_up(family, "Sam")
    board = seed_board(family, quinn, visibility="household")
    card = seed_card(family, board, assignees=(sam,))
    heard: list[tuple[str, set[str]]] = []
    publish = family.app.state.bus.publish

    def spy(type: str, data: dict[str, Any] | None, *, audience: Any) -> None:
        heard.append((type, set(audience)))
        publish(type, data, audience=audience)

    monkeypatch.setattr(family.app.state.bus, "publish", spy)
    original = access.get_card

    def get_card_then_the_owner_makes_it_private(db: Session, member: Any, card_id: str) -> Any:
        found = original(db, member, card_id)
        with Session(family.app.state.engine) as other:  # Quinn's change, committed meanwhile
            other.execute(update(Board).where(Board.id == board).values(visibility="private"))
            other.commit()
        return found

    monkeypatch.setattr(access, "get_card", get_card_then_the_owner_makes_it_private)
    response = sam_client.patch(f"/api/v1/cards/{card}", json={"title": "Written a moment later"})
    assert response.status_code == 200
    updated = [people for kind, people in heard if kind == "card.updated"]
    assert updated == [{quinn}]
    assert robin not in updated[0]
