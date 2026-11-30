"""Fixes from the Opus review of the login code: each test is the failing case it found."""

import logging
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong import security
from erelong.models import AuthSession
from erelong.problems import Problem
from erelong.security import Throttle
from erelong.timeutil import utcnow
from tests.conftest import PASSWORD, Server, new_client

LOGIN = {"name": "Robin", "password": PASSWORD}


def from_address(server: Server, address: str) -> TestClient:
    return TestClient(server.app, base_url="http://testserver", client=(address, 5000))


def test_simultaneous_wrong_logins_cannot_all_get_past_the_limit(household: Server) -> None:
    results: list[int] = []

    def attempt() -> None:
        client = from_address(household, "203.0.113.5")
        bad = {"name": "Robin", "password": "nope nope nope"}
        results.append(client.post("/api/v1/auth/login", json=bad).status_code)

    threads = [threading.Thread(target=attempt) for _ in range(30)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    counts = Counter(results)
    assert counts[401] <= 10  # no more real password checks than the limit allows
    assert counts[429] >= 20


def test_a_stranger_cannot_lock_a_member_out_from_everywhere(household: Server) -> None:
    stranger = from_address(household, "203.0.113.66")
    for _ in range(10):
        stranger.post("/api/v1/auth/login", json={"name": "Robin", "password": "nope nope nope"})
    assert stranger.post("/api/v1/auth/login", json=LOGIN).status_code == 429
    home = from_address(household, "198.51.100.7")
    assert home.post("/api/v1/auth/login", json=LOGIN).status_code == 200


def test_a_stranger_trying_many_names_cannot_lock_out_other_addresses(household: Server) -> None:
    stranger = from_address(household, "203.0.113.66")
    for index in range(20):
        stranger.post("/api/v1/auth/login", json={"name": f"Ghost {index}", "password": "x"})
    assert stranger.post("/api/v1/auth/login", json=LOGIN).status_code == 429
    assert (
        from_address(household, "198.51.100.7").post("/api/v1/auth/login", json=LOGIN).status_code
        == 200
    )


def test_the_throttle_forgets_quiet_keys() -> None:
    now = [0.0]
    throttle = Throttle(limit=3, window=100, clock=lambda: now[0])
    for index in range(Throttle.SWEEP_ABOVE + 5):
        throttle.fail(f"name {index}")
    now[0] = 1000.0
    throttle.fail("one more")
    assert len(throttle) < 10


def test_too_many_password_checks_at_once_get_busy_not_a_crash(
    household: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = threading.BoundedSemaphore(1)
    monkeypatch.setattr(security, "_PASSWORD_WORK", gate)
    monkeypatch.setattr(security, "_PASSWORD_WAIT", 0.05)
    gate.acquire()  # every slot is taken
    try:
        response = new_client(household).post("/api/v1/auth/login", json=LOGIN)
    finally:
        gate.release()
    assert response.status_code == 503
    assert response.json()["type"].endswith("/busy")
    assert isinstance(Problem(503, "busy", "x"), Exception)


def test_a_huge_body_is_refused_before_it_is_read(household: Server) -> None:
    client = new_client(household)
    big = '{"name": "Robin", "password": "' + "x" * 200_000 + '"}'
    response = client.post(
        "/api/v1/auth/login", content=big, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
    assert response.json()["type"].endswith("/too-large")


def test_a_huge_body_with_no_length_is_cut_off_too(household: Server) -> None:
    def chunks() -> Iterator[bytes]:
        yield b'{"name": "Robin", "password": "'
        for _ in range(100):
            yield b"x" * 4096
        yield b'"}'

    response = new_client(household).post(
        "/api/v1/auth/login", content=chunks(), headers={"Content-Type": "application/json"}
    )
    # FastAPI reports a body that fails to arrive as a bad request; what matters is that it stopped.
    assert response.status_code in (400, 413)
    assert response.status_code != 200


def test_an_origin_named_in_the_settings_works_even_when_the_browser_says_same_site(
    make_server: Callable[..., Server],
) -> None:
    server = make_server(trusted_origins="https://erelong.home.example")
    headers = {"Origin": "https://erelong.home.example", "Sec-Fetch-Site": "same-site"}
    response = server.client.post("/api/v1/auth/login", json=LOGIN, headers=headers)
    assert response.status_code == 401  # through the check; there is just no household yet


def test_visitors_look_like_the_proxy_unless_it_is_trusted_and_the_server_says_so_once(
    household: Server, caplog: pytest.LogCaptureFixture
) -> None:
    proxy = from_address(household, "172.18.0.5")
    headers = {"X-Forwarded-For": "198.51.100.7", "X-Forwarded-Proto": "https"}
    with caplog.at_level(logging.WARNING, logger="erelong"):
        first = proxy.post("/api/v1/auth/login", json=LOGIN, headers=headers)
        proxy.post("/api/v1/auth/login", json=LOGIN, headers=headers)
    assert "secure" not in first.headers["set-cookie"].lower()  # the header was ignored
    warnings = [r for r in caplog.records if "ERELONG_TRUSTED_PROXIES" in r.getMessage()]
    assert len(warnings) == 1  # said once, naming the setting and the address
    assert "172.18.0.5" in warnings[0].getMessage()


def test_a_trusted_proxy_passes_on_the_visitors_address_and_scheme(
    make_server: Callable[..., Server], caplog: pytest.LogCaptureFixture
) -> None:
    server = make_server(trusted_proxies="172.18.0.0/16")
    server.client.post(
        "/api/v1/setup",
        json={"code": server.code, "household_name": "H", "name": "Robin", "password": PASSWORD},
    )
    proxy = from_address(server, "172.18.0.5")
    headers = {"X-Forwarded-For": "198.51.100.7", "X-Forwarded-Proto": "https"}
    with caplog.at_level(logging.WARNING, logger="erelong"):
        response = proxy.post("/api/v1/auth/login", json=LOGIN, headers=headers)
    assert "secure" in response.headers["set-cookie"].lower()
    assert not [r for r in caplog.records if "TRUSTED_PROXIES" in r.getMessage()]
    # Two visitors behind the one proxy do not share limits.
    for _ in range(10):
        proxy.post(
            "/api/v1/auth/login",
            json={"name": "Robin", "password": "nope nope nope"},
            headers={"X-Forwarded-For": "203.0.113.66"},
        )
    ok = proxy.post("/api/v1/auth/login", json=LOGIN, headers={"X-Forwarded-For": "198.51.100.7"})
    assert ok.status_code == 200


def test_a_host_the_server_was_not_told_about_is_refused_when_hosts_are_named(
    make_server: Callable[..., Server],
) -> None:
    server = make_server(allowed_hosts="erelong.home.example")
    wrong = server.client.get("/healthz", headers={"Host": "rebind.attacker.example"})
    assert wrong.status_code == 400
    assert (
        server.client.get("/healthz", headers={"Host": "erelong.home.example"}).status_code == 200
    )


def test_a_login_keeps_no_sign_in_time_and_expires_on_a_whole_day(household: Server) -> None:
    assert not hasattr(AuthSession, "created_at")
    with Session(household.app.state.engine) as db:
        rows = db.scalars(select(AuthSession)).all()
    assert rows
    for row in rows:
        expires = row.expires_at
        assert (expires.hour, expires.minute, expires.second, expires.microsecond) == (0, 0, 0, 0)
        assert expires > utcnow() + timedelta(days=29)


def test_signing_in_clears_out_logins_that_have_run_out(household: Server) -> None:
    from sqlalchemy import update

    with Session(household.app.state.engine) as db:
        db.execute(update(AuthSession).values(expires_at=utcnow() - timedelta(days=1)))
        db.commit()
    new_client(household).post("/api/v1/auth/login", json=LOGIN)
    with Session(household.app.state.engine) as db:
        assert len(db.scalars(select(AuthSession)).all()) == 1


def test_a_try_the_server_was_too_busy_to_check_is_not_counted_against_the_person(
    household: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = threading.BoundedSemaphore(1)
    monkeypatch.setattr(security, "_PASSWORD_WORK", gate)
    monkeypatch.setattr(security, "_PASSWORD_WAIT", 0.01)
    client = from_address(household, "198.51.100.9")
    gate.acquire()
    try:
        for _ in range(15):  # more than the limit of ten
            assert client.post("/api/v1/auth/login", json=LOGIN).status_code == 503
    finally:
        gate.release()
    assert client.post("/api/v1/auth/login", json=LOGIN).status_code == 200


def test_ten_addresses_cannot_lock_a_member_out(household: Server) -> None:
    for index in range(10):
        stranger = from_address(household, f"203.0.113.{index + 10}")
        for _ in range(10):
            stranger.post(
                "/api/v1/auth/login", json={"name": "Robin", "password": "nope nope nope"}
            )
    assert (
        from_address(household, "198.51.100.7").post("/api/v1/auth/login", json=LOGIN).status_code
        == 200
    )


def test_a_login_row_does_not_carry_the_time_it_was_made_in_its_id(household: Server) -> None:
    from ulid import ULID

    with Session(household.app.state.engine) as db:
        for row in db.scalars(select(AuthSession)):
            try:
                made = ULID.from_str(row.id).datetime
            except ValueError:
                continue
            assert abs((utcnow() - made).total_seconds()) > 3600, (
                "the id gives the sign-in time away"
            )
