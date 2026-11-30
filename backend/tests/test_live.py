"""The live-update channel's skeleton (M0): a stream that opens, carries what the server publishes
to the right people, and ends with the login."""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from erelong.api import live
from erelong.events import EVERYONE
from erelong.models import AuthSession
from erelong.security import token_hash
from tests.conftest import PASSWORD, Server, add_member, join, new_client


@contextmanager
def running(server: Server) -> Iterator[str]:
    """The stream is endless, so it is tested against a real server on a local port."""
    config = uvicorn.Config(server.app, host="127.0.0.1", port=0, log_level="warning")
    uv = uvicorn.Server(config)
    thread = threading.Thread(target=uv.run, daemon=True)
    thread.start()
    while not uv.started:
        thread.join(0.01)
    port = uv.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        uv.should_exit = True
        thread.join(5)


@contextmanager
def listening(base: str, client: TestClient) -> Iterator[Iterator[tuple[str, dict[str, object]]]]:
    """Opens the stream as this signed-in browser and yields its (event name, data) pairs."""
    cookies = {"erelong_session": client.cookies["erelong_session"]}
    with (
        httpx.Client(base_url=base, timeout=5, cookies=cookies) as http,
        http.stream("GET", "/api/v1/events/stream") as response,
    ):
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        def pairs() -> Iterator[tuple[str, dict[str, object]]]:
            name = ""
            for line in response.iter_lines():
                if line.startswith("event:"):
                    name = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    yield name, json.loads(line.split(":", 1)[1])

        yield pairs()


def test_the_stream_needs_a_login(household: Server) -> None:
    assert new_client(household).get("/api/v1/events/stream").status_code == 401


def test_it_opens_with_ready_and_carries_published_events(household: Server) -> None:
    me = household.client.get("/api/v1/auth/me").json()["member"]["id"]
    with running(household) as base, listening(base, household.client) as stream:
        assert next(stream) == ("ready", {"member_id": me})
        household.app.state.bus.publish("test.ping", {"n": 1}, audience=EVERYONE)
        assert next(stream) == ("test.ping", {"n": 1})


def test_an_event_goes_only_to_the_people_it_names(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    quinn = join(household, code)
    robin = household.client.get("/api/v1/auth/me").json()["member"]["id"]
    with (
        running(household) as base,
        listening(base, household.client) as robins,
        listening(base, quinn) as quinns,
    ):
        assert next(robins)[0] == next(quinns)[0] == "ready"
        household.app.state.bus.publish("test.private", {}, audience=[robin])
        household.app.state.bus.publish("test.everyone", {}, audience=EVERYONE)
        assert next(robins)[0] == "test.private"
        assert next(robins)[0] == "test.everyone"
        assert next(quinns)[0] == "test.everyone"  # Quinn never heard the private one


def test_a_stream_that_closes_leaves_nothing_behind(household: Server) -> None:
    bus = household.app.state.bus
    with running(household) as base:
        with listening(base, household.client) as stream:
            next(stream)
            assert bus.subscriber_count == 1
        for _ in range(250):
            if bus.subscriber_count == 0:
                break
            threading.Event().wait(0.02)
    assert bus.subscriber_count == 0


def test_the_stream_ends_when_the_login_does(
    household: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(live, "RECHECK_SECONDS", 0.2)
    with running(household) as base, listening(base, household.client) as stream:
        assert next(stream)[0] == "ready"
        assert household.client.post("/api/v1/auth/logout").status_code == 204
        assert list(stream) == []  # the server closed it


def test_a_busy_household_does_not_keep_a_dead_login_streaming(
    household: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The login is rechecked on a clock, so a steady flow of events cannot hide that it ended."""
    monkeypatch.setattr(live, "RECHECK_SECONDS", 0.3)
    bus = household.app.state.bus
    other = new_client(household)
    other.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
    with running(household) as base, listening(base, other) as stream:
        assert next(stream)[0] == "ready"
        # Another place signs the same login out behind the stream's back: no bus call, so only
        # the clock can notice.
        with Session(household.app.state.engine) as db:
            db.execute(
                delete(AuthSession).where(
                    AuthSession.token_hash == token_hash(other.cookies["erelong_session"])
                )
            )
            db.commit()
        stop = threading.Event()

        def chatter() -> None:
            while not stop.is_set():
                bus.publish("test.noise", {}, audience=EVERYONE)
                stop.wait(0.05)

        thread = threading.Thread(target=chatter, daemon=True)
        thread.start()
        try:
            for heard, _ in enumerate(stream):
                assert heard < 100, "the stream never closed"
        finally:
            stop.set()
            thread.join(2)


def test_removing_someone_closes_their_stream_at_once(household: Server) -> None:
    member, code = add_member(household, "Quinn")
    quinn = join(household, code)
    with running(household) as base, listening(base, quinn) as stream:
        assert next(stream)[0] == "ready"
        assert household.client.delete(f"/api/v1/members/{member['id']}").status_code == 204
        assert list(stream) == []


def test_a_password_change_closes_the_other_logins_streams_but_not_this_ones(
    household: Server,
) -> None:
    other = new_client(household)
    other.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
    with (
        running(household) as base,
        listening(base, household.client) as mine,
        listening(base, other) as theirs,
    ):
        assert next(mine)[0] == next(theirs)[0] == "ready"
        done = household.client.post(
            "/api/v1/auth/password",
            json={"current_password": PASSWORD, "new_password": "another long password"},
        )
        assert done.status_code == 204
        assert list(theirs) == []
        household.app.state.bus.publish("test.still-here", {}, audience=EVERYONE)
        assert next(mine)[0] == "test.still-here"


def test_publishing_must_say_who_may_hear_it(household: Server) -> None:
    with pytest.raises(TypeError):
        household.app.state.bus.publish("test.oops", {})
