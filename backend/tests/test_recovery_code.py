"""ADR-018, second paragraph: a new setup code at start, when asked for, lets whoever holds it set a
new password for an adult. Without the flag no code exists (ADR-012)."""

import re
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from erelong.security import NEW_SETUP_MESSAGE, SetupCode
from tests.conftest import PASSWORD, Server, add_member, join, new_client
from tests.test_live import listening, running

NEW = "a brand new long password"
RECOVER = "/api/v1/setup/recover"
SETUP = {"household_name": "The Test House", "name": "Robin", "password": PASSWORD}


def body(server: Server, name: str = "Robin", **over: str) -> dict[str, str]:
    return {"code": server.recovery_code, "name": name, "new_password": NEW, **over}


def sign_in(server: Server, name: str, password: str) -> int:
    login = {"name": name, "password": password}
    return int(new_client(server).post("/api/v1/auth/login", json=login).status_code)


@pytest.fixture
def home(make_server: Callable[..., Server]) -> Server:
    """A household with one adult, Robin, and a member, Quinn, then restarted over the same database
    with the flag on. ``home.client`` is not signed in."""
    first = make_server()
    assert first.client.post("/api/v1/setup", json={**SETUP, "code": first.code}).status_code == 201
    _, code = add_member(first, "Quinn")
    join(first, code)
    return make_server(new_setup_code=True)


def test_with_the_flag_off_no_code_is_printed_and_the_endpoint_says_what_a_wrong_code_says(
    make_server: Callable[..., Server],
) -> None:
    first = make_server()
    first.client.post("/api/v1/setup", json={**SETUP, "code": first.code})
    off = make_server()
    assert off.recovery_codes == []
    assert not off.app.state.recovery_code.active
    wrong = off.client.post(
        RECOVER, json={"code": "AAAA-AAAA-AAAA", "name": "Robin", "new_password": NEW}
    )
    assert wrong.status_code == 403
    assert wrong.json()["type"].endswith("/wrong-setup-code")
    # The same words and shape as a wrong code when a code does exist, so nothing is given away.
    on = make_server(new_setup_code=True)
    also_wrong = on.client.post(
        RECOVER, json={"code": "AAAA-AAAA-AAAA", "name": "Robin", "new_password": NEW}
    )
    assert also_wrong.status_code == 403
    assert also_wrong.json() == wrong.json()
    # The first setup code does not open it either.
    assert off.client.post(RECOVER, json={**body(on), "code": first.code}).status_code == 403
    assert sign_in(off, "Robin", PASSWORD) == 200


def test_with_the_flag_on_and_a_household_exactly_one_code_is_printed(home: Server) -> None:
    assert len(home.recovery_codes) == 1
    assert home.codes == []  # not the first-run code: a household exists
    assert home.recovery_code.count("-") == 2
    assert home.app.state.recovery_code.active


def test_with_the_flag_on_and_no_household_only_the_first_setup_code_is_printed(
    make_server: Callable[..., Server],
) -> None:
    server = make_server(new_setup_code=True)
    assert server.recovery_codes == []
    assert len(server.codes) == 1
    assert server.client.get("/api/v1/setup/status").json() == {"needs_setup": True}
    done = server.client.post("/api/v1/setup", json={**SETUP, "code": server.code})
    assert done.status_code == 201  # first-run setup behaves as before
    assert not server.app.state.recovery_code.active
    nothing = server.client.post(
        RECOVER, json={"code": server.code, "name": "Robin", "new_password": NEW}
    )
    assert nothing.status_code == 403


def test_the_flag_reads_as_a_plain_boolean_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from erelong.config import Settings

    monkeypatch.delenv("ERELONG_NEW_SETUP_CODE", raising=False)
    assert Settings().new_setup_code is False
    for text in ("true", "1", "yes", "TRUE"):
        monkeypatch.setenv("ERELONG_NEW_SETUP_CODE", text)
        assert Settings().new_setup_code is True
    monkeypatch.setenv("ERELONG_NEW_SETUP_CODE", "false")
    assert Settings().new_setup_code is False


def test_the_printed_message_says_it_is_new_and_what_to_do_afterwards(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = SetupCode(message=NEW_SETUP_MESSAGE)
    code.issue()
    err = capsys.readouterr().err
    assert "NEW setup code" in err
    assert "new password for an adult" in err
    assert "Remove ERELONG_NEW_SETUP_CODE" in err
    assert re.search(r"[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$", err.strip())
    # The first-run message is unchanged.
    first = SetupCode()
    first.issue()
    assert "erelong has no household yet" in capsys.readouterr().err


def test_a_wrong_code_is_refused_and_changes_nothing(home: Server) -> None:
    response = home.client.post(RECOVER, json=body(home, code="AAAA-AAAA-AAAA"))
    assert response.status_code == 403
    assert response.json()["type"].endswith("/wrong-setup-code")
    assert sign_in(home, "Robin", PASSWORD) == 200
    assert home.app.state.recovery_code.check(home.recovery_code)  # a stranger did not use it up


def test_wrong_guesses_are_throttled_per_address_and_never_retire_the_code(home: Server) -> None:
    for _ in range(20):
        assert home.client.post(RECOVER, json=body(home, code="AAAA-AAAA-AAAA")).status_code == 403
    blocked = home.client.post(RECOVER, json=body(home))
    assert blocked.status_code == 429  # that address waits, even with the right code
    assert int(blocked.headers["Retry-After"]) > 0
    assert len(home.recovery_codes) == 1
    other = TestClient(home.app, base_url="http://testserver", client=("203.0.113.9", 5000))
    assert other.post(RECOVER, json=body(home)).status_code == 204  # the code is still good


def test_recover_guesses_and_setup_guesses_are_counted_apart(home: Server) -> None:
    for _ in range(20):
        home.client.post(RECOVER, json=body(home, code="AAAA-AAAA-AAAA"))
    assert (
        home.client.post("/api/v1/setup", json={**SETUP, "code": "AAAA-AAAA-AAAA"}).status_code
        == 409
    )


def test_the_right_code_with_a_members_name_is_refused_and_not_spent(home: Server) -> None:
    refused = home.client.post(RECOVER, json=body(home, name="Quinn"))
    assert refused.status_code == 422
    assert refused.json()["type"].endswith("/not-an-adult")
    assert refused.json()["title"] == "That name is not an adult who has joined."
    assert sign_in(home, "Quinn", PASSWORD) == 200  # nothing changed
    assert home.client.post(RECOVER, json=body(home)).status_code == 204  # still works


def test_the_right_code_with_an_unknown_name_is_refused_and_not_spent(home: Server) -> None:
    assert home.client.post(RECOVER, json=body(home, name="Nobody Here")).status_code == 422
    assert home.client.post(RECOVER, json=body(home)).status_code == 204


def test_an_adult_who_has_not_joined_cannot_be_recovered(home: Server) -> None:
    home.client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
    pending, _ = add_member(home, "Sam", "adult")
    assert pending["pending"] is True
    refused = home.client.post(RECOVER, json=body(home, name="Sam"))
    assert refused.status_code == 422
    assert refused.json()["type"].endswith("/not-an-adult")
    assert sign_in(home, "Sam", NEW) == 401  # no password was made for them


def test_the_right_code_sets_the_adults_password_ends_every_sign_in_and_is_spent(
    home: Server,
) -> None:
    other, another = new_client(home), new_client(home)
    for client in (other, another):
        client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
        assert client.get("/api/v1/auth/me").status_code == 200
    response = home.client.post(RECOVER, json=body(home, name="  robin "))  # loose, like login
    assert response.status_code == 204
    assert response.content == b""
    assert other.get("/api/v1/auth/me").status_code == 401
    assert another.get("/api/v1/auth/me").status_code == 401
    assert sign_in(home, "Robin", PASSWORD) == 401
    assert sign_in(home, "Robin", NEW) == 200
    assert not home.app.state.recovery_code.active
    again = home.client.post(RECOVER, json=body(home, new_password="another new password"))
    assert again.status_code == 403
    assert sign_in(home, "Robin", "another new password") == 401
    assert sign_in(home, "Robin", NEW) == 200


def test_the_code_can_be_typed_loosely(home: Server) -> None:
    typed = home.recovery_code.lower().replace("-", " ")
    assert home.client.post(RECOVER, json=body(home, code=typed)).status_code == 204


def test_it_works_for_any_adult_not_only_the_first(home: Server) -> None:
    home.client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
    _, code = add_member(home, "Sam", "adult")
    join(home, code, "sams own password")
    assert home.client.post(RECOVER, json=body(home, name="Sam")).status_code == 204
    assert sign_in(home, "Sam", NEW) == 200
    assert sign_in(home, "Robin", PASSWORD) == 200  # nobody else is touched


def test_a_short_new_password_is_refused_without_spending_the_code_or_echoing_it(
    home: Server,
) -> None:
    response = home.client.post(RECOVER, json=body(home, new_password="Zq7!k"))
    assert response.status_code == 422
    assert "Zq7!k" not in response.text
    assert home.client.post(RECOVER, json=body(home)).status_code == 204


def test_neither_the_code_nor_the_password_is_ever_in_a_response(home: Server) -> None:
    replies = [
        home.client.post(RECOVER, json=body(home, code="AAAA-AAAA-AAAA")),
        home.client.post(RECOVER, json=body(home, name="Quinn")),
        home.client.post(RECOVER, json=body(home)),
        home.client.post(RECOVER, json=body(home)),
    ]
    for reply in replies:
        assert home.recovery_code not in reply.text
        assert NEW not in reply.text
        assert NEW not in "".join(reply.headers.values())


def test_the_adults_open_live_stream_is_closed(home: Server) -> None:
    robin = new_client(home)
    robin.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
    with running(home) as base, listening(base, robin) as stream:
        assert next(stream)[0] == "ready"
        assert home.client.post(RECOVER, json=body(home)).status_code == 204
        assert list(stream) == []


def test_an_adult_locked_out_by_wrong_tries_can_sign_in_again_after_recovery(home: Server) -> None:
    for _ in range(10):
        home.client.post("/api/v1/auth/login", json={"name": "Robin", "password": "nope nope nope"})
    assert (
        home.client.post(
            "/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD}
        ).status_code
        == 429
    )
    assert home.client.post(RECOVER, json=body(home)).status_code == 204
    login = home.client.post("/api/v1/auth/login", json={"name": "Robin", "password": NEW})
    assert login.status_code == 200


def test_it_is_not_behind_a_feature_switch(home: Server) -> None:
    assert home.client.get("/api/v1/features").json()["features"]["password-reset"] is False
    assert home.client.post(RECOVER, json=body(home)).status_code == 204


def test_first_run_setup_still_refuses_once_a_household_exists(home: Server) -> None:
    response = home.client.post("/api/v1/setup", json={**SETUP, "code": home.recovery_code})
    assert response.status_code == 409
    assert response.json()["type"].endswith("/setup-done")
