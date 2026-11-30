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

from erelong.api import live
from tests.conftest import Server, add_member, join, new_client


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
        household.app.state.bus.publish("test.ping", {"n": 1})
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
        household.app.state.bus.publish("test.everyone", {})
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
