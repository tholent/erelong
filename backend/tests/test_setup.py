"""ADR-012: the household and its first adult are made with the one-time setup code."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from erelong.models import Household
from tests.conftest import PASSWORD, Server

BODY = {"household_name": "The Test House", "name": "Robin", "password": PASSWORD}


def test_a_new_install_needs_setup_and_prints_one_code(server: Server) -> None:
    assert server.client.get("/api/v1/setup/status").json() == {"needs_setup": True}
    assert len(server.codes) == 1
    assert server.code.count("-") == 2


def test_the_code_is_never_in_an_api_response(server: Server) -> None:
    bodies = [
        server.client.get("/api/v1/setup/status").text,
        server.client.post("/api/v1/setup", json={**BODY, "code": "WRONG-WRONG-WRNG"}).text,
        server.client.get("/healthz").text,
    ]
    assert not any(server.code in body for body in bodies)


def test_a_wrong_code_is_refused_and_makes_nothing(server: Server) -> None:
    response = server.client.post("/api/v1/setup", json={**BODY, "code": "AAAA-AAAA-AAAA"})
    assert response.status_code == 403
    assert response.json()["type"].endswith("/wrong-setup-code")
    assert server.client.get("/api/v1/setup/status").json() == {"needs_setup": True}
    assert server.client.get("/api/v1/auth/me").status_code == 401


def test_the_right_code_makes_the_household_and_signs_in_the_first_adult(server: Server) -> None:
    response = server.client.post("/api/v1/setup", json={**BODY, "code": server.code})
    assert response.status_code == 201
    body = response.json()
    assert body["member"]["role"] == "adult"
    assert body["member"]["pending"] is False
    assert body["household"]["name"] == "The Test House"
    assert server.client.get("/api/v1/auth/me").json()["member"]["name"] == "Robin"
    assert server.client.get("/api/v1/setup/status").json() == {"needs_setup": False}


def test_the_code_can_be_typed_in_lower_case_and_without_dashes(server: Server) -> None:
    typed = server.code.lower().replace("-", " ")
    response = server.client.post("/api/v1/setup", json={**BODY, "code": typed})
    assert response.status_code == 201


def test_once_set_up_the_page_refuses_everyone_even_with_the_old_code(household: Server) -> None:
    for code in (household.code, "AAAA-AAAA-AAAA"):
        response = household.client.post("/api/v1/setup", json={**BODY, "code": code})
        assert response.status_code == 409
        assert response.json()["type"].endswith("/setup-done")


def test_wrong_guesses_cost_the_guesser_not_the_owner(server: Server) -> None:
    """A stranger's tries must not use up the owner's code (the review's finding 5)."""
    for _ in range(20):
        assert (
            server.client.post("/api/v1/setup", json={**BODY, "code": "AAAA-AAAA-AAAA"}).status_code
            == 403
        )
    blocked = server.client.post("/api/v1/setup", json={**BODY, "code": server.code})
    assert blocked.status_code == 429  # that address has to wait, even with the right code
    assert len(server.codes) == 1  # no new code was printed, and the old one is still good
    assert server.app.state.setup_code.check(server.code)


def test_a_different_address_still_gets_in_with_the_right_code(server: Server) -> None:
    for _ in range(20):
        server.client.post("/api/v1/setup", json={**BODY, "code": "AAAA-AAAA-AAAA"})
    other = TestClient(server.app, base_url="http://testserver", client=("203.0.113.9", 5000))
    assert other.post("/api/v1/setup", json={**BODY, "code": server.code}).status_code == 201


def test_a_restart_before_setup_prints_a_fresh_code_and_after_setup_prints_none(
    make_server: Callable[..., Server],
) -> None:
    first = make_server()
    assert len(first.codes) == 1
    second = make_server()
    assert len(second.codes) == 1  # a new one, because there is still no household
    second.client.post("/api/v1/setup", json={**BODY, "code": second.code})
    third = make_server()
    assert third.codes == []  # a household exists: nothing is printed, nothing to guess
    assert third.client.get("/api/v1/setup/status").json() == {"needs_setup": False}


def test_the_database_itself_refuses_a_second_household(household: Server) -> None:
    with Session(household.app.state.engine) as db:
        db.add(Household(name="Another"))
        with pytest.raises(IntegrityError):
            db.flush()


def test_setup_checks_its_input(server: Server) -> None:
    response = server.client.post(
        "/api/v1/setup", json={**BODY, "code": server.code, "password": "Zq7!k"}
    )
    assert response.status_code == 422
    assert "Zq7!k" not in response.text  # what was typed is never echoed back
    bad_zone = server.client.post(
        "/api/v1/setup", json={**BODY, "code": server.code, "tz": "Not/AZone"}
    )
    assert bad_zone.status_code == 422
    with Session(server.app.state.engine) as db:
        assert db.scalars(select(Household)).first() is None
