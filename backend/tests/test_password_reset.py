"""ADR-018, first paragraph: an adult sets a new password for another member."""

import threading

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong import security
from erelong.models import Member
from tests.conftest import PASSWORD, Server, add_member, my_id, new_client, sign_up
from tests.test_live import listening, running

NEW = "a brand new long password"


def sign_in(server: Server, name: str, password: str) -> int:
    body = {"name": name, "password": password}
    return int(new_client(server).post("/api/v1/auth/login", json=body).status_code)


def reset(server: Server, member_id: str, password: str = NEW) -> int:
    response = server.client.post(
        f"/api/v1/members/{member_id}/password", json={"new_password": password}
    )
    return int(response.status_code)


def test_an_adult_sets_a_members_password_and_their_old_sign_ins_end(family: Server) -> None:
    quinn_id, quinn = sign_up(family, "Quinn")
    other_device = new_client(family)
    other_device.post("/api/v1/auth/login", json={"name": "Quinn", "password": PASSWORD})
    response = family.client.post(
        f"/api/v1/members/{quinn_id}/password", json={"new_password": NEW}
    )
    assert response.status_code == 204
    assert response.content == b""
    assert quinn.get("/api/v1/auth/me").status_code == 401
    assert other_device.get("/api/v1/auth/me").status_code == 401  # all of them, not just one
    assert sign_in(family, "Quinn", PASSWORD) == 401
    assert sign_in(family, "Quinn", NEW) == 200
    assert family.client.get("/api/v1/auth/me").status_code == 200  # the adult stays signed in


def test_an_open_live_stream_of_that_member_is_closed(family: Server) -> None:
    quinn_id, quinn = sign_up(family, "Quinn")
    with running(family) as base, listening(base, quinn) as stream:
        assert next(stream)[0] == "ready"
        assert reset(family, quinn_id) == 204
        assert list(stream) == []  # the server closed it


def test_an_adult_can_set_another_adults_password(family: Server) -> None:
    sam_id, sam = sign_up(family, "Sam", "adult")
    assert reset(family, sam_id) == 204
    assert sam.get("/api/v1/auth/me").status_code == 401
    assert sign_in(family, "Sam", NEW) == 200
    # And back: the powers are equal.
    back = new_client(family)
    back.post("/api/v1/auth/login", json={"name": "Sam", "password": NEW})
    robin_id = my_id(family)
    assert (
        back.post(
            f"/api/v1/members/{robin_id}/password", json={"new_password": "robins new password"}
        ).status_code
        == 204
    )
    assert family.client.get("/api/v1/auth/me").status_code == 401
    assert sign_in(family, "Robin", "robins new password") == 200


def test_a_plain_member_cannot_set_anyones_password(family: Server) -> None:
    quinn_id, quinn = sign_up(family, "Quinn")
    robin_id = my_id(family)
    for target in (robin_id, quinn_id):
        response = quinn.post(f"/api/v1/members/{target}/password", json={"new_password": NEW})
        assert response.status_code == 403
        assert response.json()["type"].endswith("/adults-only")
    assert sign_in(family, "Robin", PASSWORD) == 200
    assert sign_in(family, "Quinn", PASSWORD) == 200


def test_a_stranger_gets_401(family: Server) -> None:
    quinn_id, _ = sign_up(family, "Quinn")
    response = new_client(family).post(
        f"/api/v1/members/{quinn_id}/password", json={"new_password": NEW}
    )
    assert response.status_code == 401


def test_your_own_password_has_its_own_endpoint(family: Server) -> None:
    response = family.client.post(
        f"/api/v1/members/{my_id(family)}/password", json={"new_password": NEW}
    )
    assert response.status_code == 409
    assert response.json()["type"].endswith("/use-change-password")
    assert sign_in(family, "Robin", PASSWORD) == 200


def test_someone_who_has_not_joined_needs_a_join_code_not_a_password(family: Server) -> None:
    pending, _ = add_member(family, "Quinn")
    response = family.client.post(
        f"/api/v1/members/{pending['id']}/password", json={"new_password": NEW}
    )
    assert response.status_code == 409
    assert response.json()["type"].endswith("/not-joined-yet")
    assert sign_in(family, "Quinn", NEW) == 401  # still cannot sign in


def test_an_unknown_member_is_404(family: Server) -> None:
    response = family.client.post(
        "/api/v1/members/01JNOSUCHMEMBER00000000000/password", json={"new_password": NEW}
    )
    assert response.status_code == 404


def test_it_is_off_until_the_switch_is_on(household: Server) -> None:
    member, _ = add_member(household, "Quinn")
    response = household.client.post(
        f"/api/v1/members/{member['id']}/password", json={"new_password": NEW}
    )
    assert response.status_code == 404
    assert response.json()["type"].endswith("/feature-off")


def test_the_password_rules_apply_and_the_password_is_never_sent_back(family: Server) -> None:
    quinn_id, _ = sign_up(family, "Quinn")
    short = "Zq7!k"
    response = family.client.post(
        f"/api/v1/members/{quinn_id}/password", json={"new_password": short}
    )
    assert response.status_code == 422
    assert short not in response.text
    long = "x" * (security.PASSWORD_MAX + 1)
    response = family.client.post(
        f"/api/v1/members/{quinn_id}/password", json={"new_password": long}
    )
    assert response.status_code == 422
    assert long not in response.text
    assert sign_in(family, "Quinn", PASSWORD) == 200  # nothing changed
    ok = family.client.post(f"/api/v1/members/{quinn_id}/password", json={"new_password": NEW})
    assert NEW not in ok.text
    assert NEW not in "".join(f"{k}={v}" for k, v in ok.headers.items())


def test_the_new_password_is_stored_only_as_a_hash(family: Server) -> None:
    quinn_id, _ = sign_up(family, "Quinn")
    assert reset(family, quinn_id) == 204
    with Session(family.app.state.engine) as db:
        stored = db.scalars(select(Member.password_hash).where(Member.id == quinn_id)).one()
    assert stored is not None
    assert stored.startswith("$argon2id$")
    assert NEW not in stored


def test_every_call_counts_against_the_adult_even_a_refused_one(family: Server) -> None:
    quinn_id, _ = sign_up(family, "Quinn")
    own = my_id(family)
    for _ in range(5):
        assert reset(family, own) == 409
    for _ in range(5):
        assert reset(family, quinn_id) == 204
    blocked = family.client.post(f"/api/v1/members/{quinn_id}/password", json={"new_password": NEW})
    assert blocked.status_code == 429
    assert blocked.json()["type"].endswith("/too-many-tries")
    assert int(blocked.headers["Retry-After"]) > 0
    assert sign_in(family, "Quinn", NEW) == 200  # the refused call changed nothing


def test_each_adult_has_their_own_count(family: Server) -> None:
    quinn_id, _ = sign_up(family, "Quinn")
    _, sam = sign_up(family, "Sam", "adult")
    own = my_id(family)
    for _ in range(10):
        reset(family, own)
    assert reset(family, quinn_id) == 429
    response = sam.post(f"/api/v1/members/{quinn_id}/password", json={"new_password": NEW})
    assert response.status_code == 204


def test_a_try_the_server_was_too_busy_for_is_not_counted(
    family: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    quinn_id, _ = sign_up(family, "Quinn")
    gate = threading.BoundedSemaphore(1)
    monkeypatch.setattr(security, "_PASSWORD_WORK", gate)
    monkeypatch.setattr(security, "_PASSWORD_WAIT", 0.01)
    gate.acquire()  # every slot is taken
    try:
        for _ in range(12):
            assert reset(family, quinn_id) == 503
    finally:
        gate.release()
    assert reset(family, quinn_id) == 204  # never counted, so never blocked
