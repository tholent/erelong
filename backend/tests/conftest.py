"""Shared fixtures. Every name, password and household here is made up (P9)."""

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine

from erelong.app import create_app
from erelong.config import Settings
from erelong.security import SetupCode

PASSWORD = "correct horse battery"
ORIGIN = "http://testserver"


@dataclass
class Server:
    app: FastAPI
    client: TestClient
    codes: list[str] = field(default_factory=list)

    @property
    def code(self) -> str:
        return self.codes[-1]


def _empty_database(url: str) -> None:
    """Start each test on a database with nothing in it (SQLite files are new already)."""
    engine = create_engine(url)
    metadata = MetaData()
    metadata.reflect(engine)
    metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def make_server(tmp_path: Path) -> Iterator[Callable[..., Server]]:
    """Builds servers over one database, so a test can stop one and start another."""
    database_url = os.environ.get("ERELONG_TEST_DATABASE_URL")
    if database_url:
        _empty_database(database_url)
    opened: list[TestClient] = []

    def build(extra_features: dict[str, str] | None = None, **overrides: object) -> Server:
        settings = Settings(
            data_dir=tmp_path,
            database_url=database_url,
            **overrides,  # type: ignore[arg-type]
        )
        app = create_app(settings, extra_features)
        codes: list[str] = []
        app.state.setup_code = SetupCode(emit=codes.append)
        client = TestClient(app, base_url=ORIGIN)
        client.__enter__()
        opened.append(client)
        return Server(app, client, codes)

    yield build
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def server(make_server: Callable[..., Server]) -> Server:
    return make_server()


@pytest.fixture
def household(server: Server) -> Server:
    """A server that has been set up: one adult, 'Robin', signed in on ``server.client``."""
    response = server.client.post(
        "/api/v1/setup",
        json={
            "code": server.code,
            "household_name": "The Test House",
            "name": "Robin",
            "password": PASSWORD,
            "tz": "Europe/Paris",
        },
    )
    assert response.status_code == 201, response.text
    return server


def new_client(server: Server) -> TestClient:
    """Another browser: its own cookies."""
    return TestClient(server.app, base_url=ORIGIN)


def add_member(server: Server, name: str, role: str = "member") -> tuple[dict[str, object], str]:
    response = server.client.post("/api/v1/members", json={"name": name, "role": role})
    assert response.status_code == 201, response.text
    body = response.json()
    return body["member"], body["join_code"]


def join(server: Server, code: str, password: str = PASSWORD) -> TestClient:
    """Someone uses their join code in their own browser; returns that browser, signed in."""
    client = new_client(server)
    response = client.post("/api/v1/join", json={"code": code, "password": password})
    assert response.status_code == 200, response.text
    return client
