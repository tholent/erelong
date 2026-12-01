"""Shared fixtures. Every name, password and household here is made up (P9)."""

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, func, select
from sqlalchemy.orm import Session

from erelong.app import create_app
from erelong.config import Settings
from erelong.models import (
    Board,
    BoardColumn,
    BoardShare,
    Card,
    CardAssignee,
    ChecklistItem,
    Member,
)
from erelong.security import SetupCode
from erelong.timeutil import utcnow

PASSWORD = "correct horse battery"
ORIGIN = "http://testserver"


@dataclass
class Server:
    app: FastAPI
    client: TestClient
    codes: list[str] = field(default_factory=list)
    recovery_codes: list[str] = field(default_factory=list)

    @property
    def code(self) -> str:
        return self.codes[-1]

    @property
    def recovery_code(self) -> str:
        return self.recovery_codes[-1]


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
        recovery_codes: list[str] = []
        app.state.recovery_code = SetupCode(emit=recovery_codes.append)
        client = TestClient(app, base_url=ORIGIN)
        client.__enter__()
        opened.append(client)
        return Server(app, client, codes, recovery_codes)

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


# The M1 switches, all on, for tests of the features themselves.
ALL_FEATURES = "boards,cards,today,password-reset,appearance"


@pytest.fixture
def family(make_server: Callable[..., Server]) -> Server:
    """Like ``household``, with every M1 switch on. One adult, 'Robin', is signed in on
    ``server.client``."""
    server = make_server(features=ALL_FEATURES)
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


def sign_up(server: Server, name: str, role: str = "member") -> tuple[str, TestClient]:
    """Adds a member (as Robin) who joins in their own browser: (the member's id, their browser)."""
    member, code = add_member(server, name, role)
    return str(member["id"]), join(server, code)


def my_id(server: Server) -> str:
    """The id of whoever is signed in on ``server.client``."""
    return str(server.client.get("/api/v1/auth/me").json()["member"]["id"])


def seed_board(
    server: Server,
    owner_id: str,
    *,
    visibility: str = "household",
    shared_with: tuple[str, ...] = (),
    kind: str = "kanban",
    name: str = "Groceries",
    columns: tuple[str, ...] = ("To do", "Doing", "Done"),
) -> str:
    """Puts a board straight into the database (not through the API), with its columns, the last
    of which is the 'done' column on a kanban board. Returns the board's id."""
    with Session(server.app.state.engine) as db:
        owner = db.get_one(Member, owner_id)
        board = Board(
            household_id=owner.household_id,
            owner_id=owner_id,
            name=name,
            kind=kind,
            visibility=visibility,
        )
        db.add(board)
        db.flush()
        for index, column in enumerate(columns):
            db.add(
                BoardColumn(
                    board_id=board.id,
                    name=column,
                    position=index,
                    is_done=kind == "kanban" and index == len(columns) - 1,
                )
            )
        db.add_all(BoardShare(board_id=board.id, member_id=member) for member in shared_with)
        db.commit()
        return board.id


def seed_card(
    server: Server,
    board_id: str,
    *,
    title: str = "Milk",
    column: int = 0,
    assignees: tuple[str, ...] = (),
    due_at: datetime | None = None,
    type: str = "task",
    items: tuple[str, ...] = (),
) -> str:
    """Puts a card straight into the database, in the board's column number ``column``."""
    with Session(server.app.state.engine) as db:
        columns = list(
            db.scalars(
                select(BoardColumn)
                .where(BoardColumn.board_id == board_id)
                .order_by(BoardColumn.position)
            )
        )
        count = db.scalar(
            select(func.count()).select_from(Card).where(Card.column_id == columns[column].id)
        )
        card = Card(
            board_id=board_id,
            column_id=columns[column].id,
            type=type,
            content={"title": title, "description": ""},
            position=count or 0,
            due_at=due_at,
            labels=[],
            status="done" if columns[column].is_done else "open",
            done_at=utcnow() if columns[column].is_done else None,
        )
        db.add(card)
        db.flush()
        db.add_all(CardAssignee(card_id=card.id, member_id=member) for member in assignees)
        db.add_all(
            ChecklistItem(card_id=card.id, text=text, position=index)
            for index, text in enumerate(items)
        )
        db.commit()
        return card.id
