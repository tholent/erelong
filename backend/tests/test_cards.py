"""Cards: making, changing, moving, finishing, hiding, the done list and trip cards. Boards are put
straight into the database (``seed_board``), so these tests do not lean on the board endpoints."""

import base64
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select, update
from sqlalchemy.orm import Session

from erelong.ids import new_id
from erelong.models import BoardColumn, Card, CardAssignee, ChecklistItem
from tests.conftest import Server, my_id, seed_board, seed_card, sign_up
from tests.test_live import listening, running

Heard = list[tuple[str, dict[str, Any], frozenset[str]]]


@pytest.fixture
def heard(family: Server, monkeypatch: pytest.MonkeyPatch) -> Heard:
    """Every event the server publishes, with the people it goes to."""
    log: Heard = []

    def record(type: str, data: dict[str, Any] | None, *, audience: Any) -> None:
        log.append((type, data or {}, frozenset(audience)))

    monkeypatch.setattr(family.app.state.bus, "publish", record)
    return log


def _columns(server: Server, board_id: str) -> list[str]:
    with Session(server.app.state.engine) as db:
        return list(
            db.scalars(
                select(BoardColumn.id)
                .where(BoardColumn.board_id == board_id)
                .order_by(BoardColumn.position)
            )
        )


def _in_column(server: Server, column_id: str) -> list[tuple[str, int]]:
    """(title, position) of what sits in a column, by position."""
    with Session(server.app.state.engine) as db:
        cards = db.scalars(
            select(Card).where(Card.column_id == column_id).order_by(Card.position, Card.id)
        )
        return [(card.content["title"], card.position) for card in cards]


def _titles(server: Server, column_id: str) -> list[str]:
    positions = _in_column(server, column_id)
    assert [position for _, position in positions] == list(
        range(len(positions))
    )  # no gaps, no ties
    return [title for title, _ in positions]


def _row(server: Server, card_id: str) -> Card:
    with Session(server.app.state.engine) as db:
        return db.get_one(Card, card_id)


def _put_done(client: TestClient, card_id: str, done: bool = True) -> dict[str, Any]:
    response = client.put(f"/api/v1/cards/{card_id}/done", json={"done": done})
    assert response.status_code == 200, response.text
    return dict(response.json())


def _move(client: TestClient, card_id: str, column_id: str, index: int | None = None) -> Any:
    body: dict[str, Any] = {"column_id": column_id}
    if index is not None:
        body["index"] = index
    return client.post(f"/api/v1/cards/{card_id}/move", json=body)


def _create(client: TestClient, board_id: str, **body: Any) -> dict[str, Any]:
    response = client.post(f"/api/v1/boards/{board_id}/cards", json={"title": "Milk", **body})
    assert response.status_code == 201, response.text
    return dict(response.json())


# --- making and reading ------------------------------------------------------------------------


def test_a_card_is_made_in_the_first_open_column_with_plain_defaults(family: Server) -> None:
    board = seed_board(family, my_id(family))
    todo, _doing, _done = _columns(family, board)
    card = _create(family.client, board, title="  Oat milk ")
    assert card["title"] == "Oat milk"
    assert card["description"] == ""
    assert card["type"] == "task"
    assert card["column_id"] == todo
    assert card["position"] == 0
    assert card["status"] == "open"
    assert card["done_at"] is None
    assert card["due_at"] is None
    assert card["labels"] == [] and card["assignee_ids"] == [] and card["items"] == []
    assert card["hidden"] is False
    assert card["created_by"] == my_id(family)
    assert (card["items_total"], card["items_checked"]) == (0, 0)
    stored = _row(family, card["id"])
    assert stored.content == {"title": "Oat milk", "description": ""}
    assert stored.content_version == 1
    assert family.client.get(f"/api/v1/cards/{card['id']}").json() == card


def test_a_card_can_be_made_with_everything_at_once(family: Server) -> None:
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    _todo, doing, _done = _columns(family, board)
    card = _create(
        family.client,
        board,
        title="Camping trip",
        description="Two nights",
        type="trip",
        column_id=doing,
        due_at="2026-12-24T09:30:00+02:00",
        labels=["outdoors", "soon"],
        assignee_ids=[quinn, my_id(family)],
        items=["Tent", "Stove", "Matches"],
    )
    assert card["type"] == "trip" and card["column_id"] == doing
    assert card["description"] == "Two nights"
    assert datetime.fromisoformat(card["due_at"]) == datetime(2026, 12, 24, 7, 30, tzinfo=UTC)
    assert card["labels"] == ["outdoors", "soon"]
    assert card["assignee_ids"] == sorted([quinn, my_id(family)])
    assert [item["text"] for item in card["items"]] == ["Tent", "Stove", "Matches"]
    assert [item["position"] for item in card["items"]] == [0, 1, 2]
    assert (card["items_total"], card["items_checked"]) == (3, 0)


def test_an_aware_due_date_is_kept_as_utc(family: Server) -> None:
    board = seed_board(family, my_id(family))
    card = _create(family.client, board, due_at="2026-12-24T09:30:00-05:00")
    assert _row(family, card["id"]).due_at == datetime(2026, 12, 24, 14, 30, tzinfo=UTC)
    assert card["due_at"].endswith(("Z", "+00:00"))


def test_new_cards_go_to_the_bottom_of_their_column(family: Server) -> None:
    board = seed_board(family, my_id(family))
    todo = _columns(family, board)[0]
    for title in ("One", "Two", "Three"):
        _create(family.client, board, title=title)
    assert _titles(family, todo) == ["One", "Two", "Three"]


def test_a_card_made_in_the_done_column_is_born_done(family: Server) -> None:
    board = seed_board(family, my_id(family))
    done = _columns(family, board)[2]
    card = _create(family.client, board, column_id=done)
    assert card["status"] == "done" and card["done_at"] is not None


def test_a_board_with_only_a_done_column_has_nowhere_for_a_new_card(family: Server) -> None:
    board = seed_board(family, my_id(family), columns=("Done",))
    response = family.client.post(f"/api/v1/boards/{board}/cards", json={"title": "Milk"})
    assert response.status_code == 409
    assert response.json()["type"].endswith("/no-open-column")


def test_bad_input_is_refused_and_nothing_is_made(family: Server) -> None:
    board = seed_board(family, my_id(family))
    url = f"/api/v1/boards/{board}/cards"
    bad: list[dict[str, Any]] = [
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "ok", "description": "x" * 10001},
        {"title": "ok", "labels": [f"l{n}" for n in range(21)]},
        {"title": "ok", "labels": ["x" * 41]},
        {"title": "ok", "items": [f"item {n}" for n in range(101)]},
        {"title": "ok", "items": ["x" * 201]},
        {"title": "ok", "items": [""]},
        {"title": "ok", "type": "epic"},
        {"title": "ok", "due_at": "2026-12-24T09:30:00"},  # no timezone
        {"title": "ok", "due_at": "tomorrow"},
        {"title": "ok", "assignee_ids": "robin"},
    ]
    for body in bad:
        response = family.client.post(url, json=body)
        assert response.status_code == 422, body
        assert response.json()["type"].endswith("/invalid-request")
    assert family.client.get(url).json() == []
    # The edges are fine.
    _create(
        family.client,
        board,
        title="x" * 200,
        description="y" * 10000,
        labels=["z" * 40] * 20,
        items=["w" * 200] * 100,
    )


def test_a_column_of_another_board_is_a_bad_value_not_a_leak(family: Server) -> None:
    robin = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    mine = seed_board(family, robin)
    theirs = seed_board(family, quinn, visibility="private")
    foreign = _columns(family, theirs)[0]
    card = seed_card(family, mine)
    for column in (foreign, new_id()):
        response = family.client.post(
            f"/api/v1/boards/{mine}/cards", json={"title": "x", "column_id": column}
        )
        assert response.status_code == 422
        assert response.json()["type"].endswith("/bad-column")
        assert "Groceries" not in response.text
        assert _move(family.client, card, column).status_code == 422
    assert family.client.get(f"/api/v1/boards/{mine}/cards").json()[0]["id"] == card
    assert quinns.get(f"/api/v1/boards/{theirs}/cards").json() == []


def test_an_assignee_must_be_someone_who_can_see_the_board(family: Server) -> None:
    robin = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    private = seed_board(family, robin, visibility="private")
    shared = seed_board(family, robin, visibility="shared", shared_with=(pat,))
    for board, outsider, insider in ((private, quinn, robin), (shared, quinn, pat)):
        url = f"/api/v1/boards/{board}/cards"
        for body in (
            {"title": "x", "assignee_ids": [outsider]},
            {"title": "x", "assignee_ids": [insider, outsider]},
            {"title": "x", "assignee_ids": [new_id()]},
        ):
            response = family.client.post(url, json=body)
            assert response.status_code == 422, body
            assert response.json()["type"].endswith("/assignee-cannot-see-board")
            assert "Quinn" not in response.text and outsider not in response.text
        assert family.client.get(url).json() == []  # nothing was made
        card = _create(family.client, board, assignee_ids=[insider])
        patch = family.client.patch(
            f"/api/v1/cards/{card['id']}", json={"assignee_ids": [outsider]}
        )
        assert patch.status_code == 422
        assert family.client.get(f"/api/v1/cards/{card['id']}").json()["assignee_ids"] == [insider]


# --- changing ----------------------------------------------------------------------------------


def test_only_the_fields_sent_change(family: Server, heard: Heard) -> None:
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    card = _create(
        family.client,
        board,
        title="Milk",
        description="Two litres",
        due_at="2026-12-24T09:30:00+00:00",
        labels=["a"],
        assignee_ids=[quinn],
    )
    url = f"/api/v1/cards/{card['id']}"

    def patch(**body: Any) -> dict[str, Any]:
        response = family.client.patch(url, json=body)
        assert response.status_code == 200, response.text
        return dict(response.json())

    after = patch(title="Oat milk")
    assert after["title"] == "Oat milk" and after["description"] == "Two litres"
    assert after["due_at"] == card["due_at"] and after["labels"] == ["a"]
    assert after["assignee_ids"] == [quinn] and after["type"] == "task"
    assert patch(description="One litre")["title"] == "Oat milk"
    assert _row(family, card["id"]).content == {"title": "Oat milk", "description": "One litre"}
    assert patch(description="")["description"] == ""
    moved = patch(due_at="2026-12-25T10:00:00+01:00")
    assert datetime.fromisoformat(moved["due_at"]) == datetime(2026, 12, 25, 9, 0, tzinfo=UTC)
    assert patch(due_at=None)["due_at"] is None  # null clears it
    assert patch(labels=["x", "y"])["labels"] == ["x", "y"]
    assert patch(labels=[])["labels"] == []
    assert patch(type="trip")["type"] == "trip"
    assert patch(type="task")["type"] == "task"
    assert patch(assignee_ids=[my_id(family)])["assignee_ids"] == [my_id(family)]  # replaces
    assert patch(assignee_ids=[])["assignee_ids"] == []
    assert {kind for kind, *_ in heard} == {"card.created", "card.updated"}
    heard.clear()
    assert patch()["title"] == "Oat milk"
    assert heard == []  # an empty patch says nothing


def test_bad_changes_are_refused_and_change_nothing(family: Server) -> None:
    board = seed_board(family, my_id(family))
    card = _create(family.client, board, labels=["a"], due_at="2026-12-24T09:30:00+00:00")
    url = f"/api/v1/cards/{card['id']}"
    for body in (
        {"title": None},
        {"title": ""},
        {"title": "x" * 201},
        {"description": None},
        {"labels": None},
        {"labels": [f"l{n}" for n in range(21)]},
        {"assignee_ids": None},
        {"type": None},
        {"type": "epic"},
        {"due_at": "2026-12-24T09:30:00"},
        {"title": "fine", "type": "epic"},
    ):
        assert family.client.patch(url, json=body).status_code == 422, body
    assert family.client.get(url).json() == card


def test_there_is_no_card_delete_yet(family: Server) -> None:
    card = seed_card(family, seed_board(family, my_id(family)))
    assert family.client.delete(f"/api/v1/cards/{card}").status_code == 405
    assert _row(family, card)


# --- listing -----------------------------------------------------------------------------------


def test_the_board_list_is_the_open_cards_in_board_order(family: Server) -> None:
    board = seed_board(family, my_id(family))
    todo, doing, done = _columns(family, board)
    seed_card(family, board, title="Doing 1", column=1)
    seed_card(family, board, title="Todo 1", column=0)
    seed_card(family, board, title="Finished", column=2)
    seed_card(family, board, title="Todo 2", column=0)
    seed_card(family, board, title="Doing 2", column=1)
    cards = family.client.get(f"/api/v1/boards/{board}/cards").json()
    assert [c["title"] for c in cards] == ["Todo 1", "Todo 2", "Doing 1", "Doing 2"]
    assert [c["column_id"] for c in cards] == [todo, todo, doing, doing]
    assert all(c["status"] == "open" and c["hidden"] is False for c in cards)
    assert "items" not in cards[0]
    assert done not in {c["column_id"] for c in cards}


def test_the_list_carries_checklist_counts_and_assignees_in_one_go(family: Server) -> None:
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    card = seed_card(
        family, board, title="Trip", type="trip", items=("a", "b", "c"), assignees=(quinn,)
    )
    seed_card(family, board, title="Plain")
    with Session(family.app.state.engine) as db:
        db.execute(
            update(ChecklistItem)
            .where(ChecklistItem.card_id == card, ChecklistItem.text != "c")
            .values(checked=True)
        )
        db.commit()
    trip, plain = family.client.get(f"/api/v1/boards/{board}/cards").json()
    assert (trip["items_total"], trip["items_checked"]) == (3, 2)
    assert trip["assignee_ids"] == [quinn]
    assert (plain["items_total"], plain["items_checked"]) == (0, 0)
    detail = family.client.get(f"/api/v1/cards/{card}").json()
    assert [i["checked"] for i in detail["items"]] == [True, True, False]


def test_listing_does_not_ask_the_database_once_per_card(family: Server) -> None:
    board = seed_board(family, my_id(family))
    seed_card(family, board, items=("a",))
    statements = 0

    def count(*_args: object) -> None:
        nonlocal statements
        statements += 1

    engine = family.app.state.engine
    event.listen(engine, "before_cursor_execute", count)
    try:
        family.client.get(f"/api/v1/boards/{board}/cards")
        few, statements = statements, 0
        for n in range(12):
            seed_card(family, board, title=f"More {n}", items=("a", "b"))
        statements = 0
        family.client.get(f"/api/v1/boards/{board}/cards")
        many = statements
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert few == many


# --- finishing ---------------------------------------------------------------------------------


def test_done_and_reopen_keep_a_card_in_step_with_the_done_column(
    family: Server, heard: Heard
) -> None:
    robin = my_id(family)
    board = seed_board(family, robin)
    todo, _doing, done = _columns(family, board)
    seed_card(family, board, title="Old finished", column=2)
    first = seed_card(family, board, title="First", column=0)
    seed_card(family, board, title="Second", column=0)
    heard.clear()

    card = _put_done(family.client, first)
    assert card["status"] == "done" and card["done_at"] is not None
    assert card["column_id"] == done and card["position"] == 0  # the top of the done column
    assert _titles(family, done) == ["First", "Old finished"]
    assert _titles(family, todo) == ["Second"]  # the gap closed
    assert [kind for kind, *_ in heard] == ["card.moved", "card.completed"]
    assert all(data["card_id"] == first and data["column_id"] == done for _, data, _ in heard)

    heard.clear()
    card = _put_done(family.client, first, False)
    assert card["status"] == "open" and card["done_at"] is None
    assert card["column_id"] == todo and card["position"] == 1  # the bottom of the first open one
    assert _titles(family, todo) == ["Second", "First"]
    assert _titles(family, done) == ["Old finished"]
    assert [kind for kind, *_ in heard] == ["card.moved", "card.updated"]


def test_done_twice_changes_nothing_and_says_nothing(family: Server, heard: Heard) -> None:
    board = seed_board(family, my_id(family))
    card = seed_card(family, board)
    first = _put_done(family.client, card)
    heard.clear()
    again = _put_done(family.client, card)
    assert again == first  # the same done_at
    assert heard == []
    _put_done(family.client, card, False)
    heard.clear()
    assert _put_done(family.client, card, False)["status"] == "open"
    assert heard == []


def test_reopening_goes_to_the_first_open_column_not_the_one_it_came_from(
    family: Server,
) -> None:
    board = seed_board(family, my_id(family))
    todo, doing, _done = _columns(family, board)
    card = seed_card(family, board, title="Wanderer", column=1)
    seed_card(family, board, title="Resident", column=0)
    assert _put_done(family.client, card)["column_id"] == _columns(family, board)[2]
    assert _put_done(family.client, card, False)["column_id"] == todo
    assert _titles(family, doing) == []
    assert _titles(family, todo) == ["Resident", "Wanderer"]


def test_a_board_with_no_open_column_cannot_reopen_a_card(family: Server) -> None:
    board = seed_board(family, my_id(family), columns=("Done",))
    card = seed_card(family, board)  # in the done column, so done
    response = family.client.put(f"/api/v1/cards/{card}/done", json={"done": False})
    assert response.status_code == 409
    assert response.json()["type"].endswith("/no-open-column")
    stored = _row(family, card)
    assert stored.status == "done" and stored.done_at is not None


def test_on_a_board_with_no_done_column_done_is_just_a_state(family: Server, heard: Heard) -> None:
    board = seed_board(family, my_id(family), kind="lists", columns=("Only",))
    only = _columns(family, board)[0]
    first = seed_card(family, board, title="First")
    second = seed_card(family, board, title="Second")
    heard.clear()
    card = _put_done(family.client, first)
    assert card["status"] == "done" and card["done_at"] is not None
    assert card["column_id"] == only and card["position"] == 0  # it stays where it was
    assert [kind for kind, *_ in heard] == ["card.completed"]
    # A move on such a board changes position only, never the state.
    assert _move(family.client, first, only, 5).json()["status"] == "done"
    assert _move(family.client, second, only, 0).json()["status"] == "open"
    assert _titles(family, only) == ["Second", "First"]
    heard.clear()
    card = _put_done(family.client, first, False)
    assert card["status"] == "open" and card["done_at"] is None
    assert card["column_id"] == only
    assert [kind for kind, *_ in heard] == ["card.updated"]
    assert family.client.get(f"/api/v1/boards/{board}/done").json() == {
        "cards": [],
        "next_cursor": None,
    }


def test_done_needs_a_real_flag(family: Server) -> None:
    card = seed_card(family, seed_board(family, my_id(family)))
    url = f"/api/v1/cards/{card}/done"
    assert family.client.put(url, json={}).status_code == 422
    assert family.client.put(url, json={"done": "maybe"}).status_code == 422


# --- moving ------------------------------------------------------------------------------------


def test_moving_between_columns_resequences_both(family: Server, heard: Heard) -> None:
    board = seed_board(family, my_id(family))
    todo, doing, _done = _columns(family, board)
    a, b, c = (seed_card(family, board, title=t) for t in "ABC")
    x = seed_card(family, board, title="X", column=1)
    y = seed_card(family, board, title="Y", column=1)
    heard.clear()
    card = _move(family.client, b, doing, 1).json()
    assert card["column_id"] == doing and card["position"] == 1
    assert _titles(family, todo) == ["A", "C"]
    assert _titles(family, doing) == ["X", "B", "Y"]
    assert [kind for kind, *_ in heard] == ["card.moved"]
    assert _move(family.client, a, doing, 0).status_code == 200  # the top
    assert _titles(family, doing) == ["A", "X", "B", "Y"]
    assert _move(family.client, c, doing).status_code == 200  # no index: the bottom
    assert _titles(family, doing) == ["A", "X", "B", "Y", "C"]
    assert _titles(family, todo) == []
    assert _move(family.client, x, todo, 99).json()["position"] == 0  # clamped
    assert _move(family.client, y, todo, 0).json()["position"] == 0
    assert _titles(family, todo) == ["Y", "X"]
    assert _titles(family, doing) == ["A", "B", "C"]


def test_a_move_inside_a_column_reorders(family: Server, heard: Heard) -> None:
    board = seed_board(family, my_id(family))
    todo = _columns(family, board)[0]
    a, b, c, d = (seed_card(family, board, title=t) for t in "ABCD")
    heard.clear()
    _move(family.client, a, todo, 2)
    assert _titles(family, todo) == ["B", "C", "A", "D"]
    _move(family.client, d, todo, 0)
    assert _titles(family, todo) == ["D", "B", "C", "A"]
    _move(family.client, d, todo)  # to the bottom
    assert _titles(family, todo) == ["B", "C", "A", "D"]
    _move(family.client, b, todo, 0)  # already there: nothing changes
    assert _titles(family, todo) == ["B", "C", "A", "D"]
    assert [kind for kind, *_ in heard] == ["card.moved"] * 3
    assert _move(family.client, c, todo, -1).status_code == 422


def test_moving_into_and_out_of_the_done_column_finishes_and_reopens(
    family: Server, heard: Heard
) -> None:
    board = seed_board(family, my_id(family))
    _todo, doing, done = _columns(family, board)
    card = seed_card(family, board, title="Card")
    seed_card(family, board, title="Resident", column=2)
    heard.clear()
    moved = _move(family.client, card, done, 0).json()
    assert moved["status"] == "done" and moved["done_at"] is not None
    assert _titles(family, done) == ["Card", "Resident"]
    assert [kind for kind, *_ in heard] == ["card.moved", "card.completed"]
    when = moved["done_at"]
    heard.clear()
    assert _move(family.client, card, done, 1).json()["done_at"] == when  # a reorder keeps it
    assert [kind for kind, *_ in heard] == ["card.moved"]
    back = _move(family.client, card, doing, 0).json()
    assert back["status"] == "open" and back["done_at"] is None
    assert _titles(family, done) == ["Resident"]
    assert _titles(family, doing) == ["Card"]


# --- hiding ------------------------------------------------------------------------------------


def test_hide_for_me_is_mine_alone(family: Server, heard: Heard) -> None:
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    keep = seed_card(family, board, title="Keep")
    tuck = seed_card(family, board, title="Tuck away")
    url = f"/api/v1/boards/{board}/cards"
    heard.clear()
    response = family.client.put(f"/api/v1/cards/{tuck}/hidden", json={"hidden": True})
    assert response.status_code == 200 and response.json()["hidden"] is True
    assert heard == [
        ("card.pref", {"board_id": board, "card_id": tuck}, frozenset({my_id(family)}))
    ]
    assert [c["title"] for c in family.client.get(url).json()] == ["Keep"]
    with_hidden = family.client.get(url, params={"include_hidden": "true"}).json()
    assert {c["title"]: c["hidden"] for c in with_hidden} == {"Keep": False, "Tuck away": True}
    assert family.client.get(f"/api/v1/cards/{tuck}").json()["hidden"] is True  # still reachable
    # Quinn's list and view are untouched.
    seen = quinns.get(url).json()
    assert [(c["title"], c["hidden"]) for c in seen] == [("Keep", False), ("Tuck away", False)]
    assert quinns.get(f"/api/v1/cards/{tuck}").json()["hidden"] is False
    # Quinn hiding the same card is their own choice, and undoing mine leaves theirs.
    assert quinns.put(f"/api/v1/cards/{tuck}/hidden", json={"hidden": True}).status_code == 200
    again = family.client.put(f"/api/v1/cards/{tuck}/hidden", json={"hidden": True})  # idempotent
    assert again.status_code == 200 and again.json()["hidden"] is True
    undone = family.client.put(f"/api/v1/cards/{tuck}/hidden", json={"hidden": False})
    assert undone.json()["hidden"] is False
    assert [c["title"] for c in family.client.get(url).json()] == ["Keep", "Tuck away"]
    assert [c["title"] for c in quinns.get(url).json()] == ["Keep"]
    assert (
        family.client.put(f"/api/v1/cards/{keep}/hidden", json={"hidden": False}).status_code == 200
    )
    assert all(len(who) == 1 for kind, _, who in heard if kind == "card.pref")  # one's own only
    assert {who for _, _, who in heard} == {frozenset({my_id(family)}), frozenset({quinn})}


# --- the done list -----------------------------------------------------------------------------


def _finish(server: Server, board: str, titles: list[str]) -> list[str]:
    ids = [seed_card(server, board, title=title) for title in titles]
    for card in ids:
        _put_done(server.client, card)
    return ids


def test_the_done_list_is_newest_first(family: Server) -> None:
    board = seed_board(family, my_id(family))
    ids = _finish(family, board, ["First", "Second", "Third"])
    seed_card(family, board, title="Still open")
    page = family.client.get(f"/api/v1/boards/{board}/done").json()
    assert [c["id"] for c in page["cards"]] == ids[::-1]
    assert page["next_cursor"] is None
    assert all(c["status"] == "done" and c["done_at"] for c in page["cards"])


def test_the_done_list_pages_without_skipping_or_repeating(family: Server) -> None:
    board = seed_board(family, my_id(family))
    ids = _finish(family, board, [f"Card {n}" for n in range(7)])
    url = f"/api/v1/boards/{board}/done"
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(10):
        page = family.client.get(url, params={"limit": 3, **({"cursor": cursor} if cursor else {})})
        body = page.json()
        seen += [c["id"] for c in body["cards"]]
        cursor = body["next_cursor"]
        if cursor is None:
            break
    assert seen == ids[::-1]
    full = family.client.get(url, params={"limit": 7}).json()
    assert full["next_cursor"] is None  # exactly a full page is not followed by an empty one


def test_paging_holds_when_cards_were_finished_at_the_same_moment(family: Server) -> None:
    board = seed_board(family, my_id(family))
    ids = _finish(family, board, [f"Card {n}" for n in range(6)])
    moment = datetime(2026, 11, 1, 12, 0, 0, 123456, tzinfo=UTC)
    with Session(family.app.state.engine) as db:
        db.execute(update(Card).where(Card.id.in_(ids[:5])).values(done_at=moment))
        db.commit()
    url = f"/api/v1/boards/{board}/done"
    seen: list[str] = []
    cursor: str | None = None
    while True:
        params: dict[str, Any] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        body = family.client.get(url, params=params).json()
        seen += [c["id"] for c in body["cards"]]
        cursor = body["next_cursor"]
        if cursor is None:
            break
    # The newest one first, then the five that tie, by id, newest id first.
    assert seen == [ids[5], *sorted(ids[:5], reverse=True)]
    assert len(set(seen)) == 6


def test_a_page_marker_that_is_nonsense_is_refused(family: Server) -> None:
    board = seed_board(family, my_id(family))
    _finish(family, board, ["One", "Two"])
    url = f"/api/v1/boards/{board}/done"

    def marker(text: str) -> str:
        return base64.urlsafe_b64encode(text.encode()).decode()

    for cursor in (
        "garbage",
        "!!!",
        marker("no bar"),
        marker("not-a-time|01ABC"),
        marker("2026-11-01T12:00:00|01ABC"),  # no timezone
        marker("2026-11-01T12:00:00+00:00|"),
        marker("a|b|c"),
        base64.urlsafe_b64encode(b"\xff\xfe|x").decode(),
    ):
        response = family.client.get(url, params={"cursor": cursor})
        assert response.status_code == 422, cursor
        assert response.json()["type"].endswith("/bad-cursor")
    for limit in (0, 101, -1, "many"):
        assert family.client.get(url, params={"limit": limit}).status_code == 422
    assert family.client.get(url, params={"limit": 100}).status_code == 200


def test_the_done_list_leaves_out_what_i_hid(family: Server) -> None:
    _quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    one, two = _finish(family, board, ["One", "Two"])
    family.client.put(f"/api/v1/cards/{two}/hidden", json={"hidden": True})
    url = f"/api/v1/boards/{board}/done"
    assert [c["id"] for c in family.client.get(url).json()["cards"]] == [one]
    shown = family.client.get(url, params={"include_hidden": "true"}).json()["cards"]
    assert [(c["id"], c["hidden"]) for c in shown] == [(two, True), (one, False)]
    assert [c["id"] for c in quinns.get(url).json()["cards"]] == [two, one]


# --- trip cards --------------------------------------------------------------------------------


def test_the_next_trip_copies_only_what_was_not_ticked(family: Server, heard: Heard) -> None:
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    _todo, doing, _done = _columns(family, board)
    old = seed_card(
        family,
        board,
        title="Shop 1",
        type="trip",
        column=1,
        items=("Milk", "Eggs", "Rice", "Tea"),
        assignees=(quinn,),
        due_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
    with Session(family.app.state.engine) as db:
        db.execute(
            update(ChecklistItem)
            .where(ChecklistItem.card_id == old, ChecklistItem.text.in_(["Eggs", "Tea"]))
            .values(checked=True)
        )
        db.commit()
    before = family.client.get(f"/api/v1/cards/{old}").json()
    heard.clear()
    response = family.client.post(f"/api/v1/cards/{old}/next-trip", json={"title": "Shop 2"})
    assert response.status_code == 201, response.text
    new = response.json()
    assert new["id"] != old and new["type"] == "trip" and new["title"] == "Shop 2"
    assert new["board_id"] == board and new["column_id"] == doing
    assert new["assignee_ids"] == [] and new["due_at"] is None and new["status"] == "open"
    assert [(i["text"], i["checked"], i["position"]) for i in new["items"]] == [
        ("Milk", False, 0),
        ("Rice", False, 1),
    ]
    assert {i["id"] for i in new["items"]}.isdisjoint({i["id"] for i in before["items"]})
    assert family.client.get(f"/api/v1/cards/{old}").json() == before  # the old one is as it was
    assert _titles(family, doing) == ["Shop 1", "Shop 2"]
    assert [(kind, data["card_id"]) for kind, data, _ in heard] == [("card.created", new["id"])]


def test_the_next_trip_of_a_finished_trip_starts_in_the_first_open_column(
    family: Server,
) -> None:
    board = seed_board(family, my_id(family))
    todo, _doing, done = _columns(family, board)
    old = seed_card(family, board, title="Shop 1", type="trip", column=2, items=("Milk",))
    new = family.client.post(f"/api/v1/cards/{old}/next-trip", json={"title": "Shop 2"}).json()
    assert new["column_id"] == todo and new["status"] == "open"
    assert _row(family, old).column_id == done
    only_done = seed_board(family, my_id(family), columns=("Done",))
    stuck = seed_card(family, only_done, type="trip")
    response = family.client.post(f"/api/v1/cards/{stuck}/next-trip", json={"title": "Again"})
    assert response.status_code == 409
    assert response.json()["type"].endswith("/no-open-column")


def test_a_task_card_has_no_next_trip(family: Server) -> None:
    board = seed_board(family, my_id(family))
    card = seed_card(family, board, items=("Milk",))
    response = family.client.post(f"/api/v1/cards/{card}/next-trip", json={"title": "Again"})
    assert response.status_code == 409
    assert response.json()["type"].endswith("/not-a-trip")
    assert len(family.client.get(f"/api/v1/boards/{board}/cards").json()) == 1
    trip = seed_card(family, board, type="trip")
    for body in ({}, {"title": ""}, {"title": "x" * 201}):
        assert family.client.post(f"/api/v1/cards/{trip}/next-trip", json=body).status_code == 422


# --- who can see what --------------------------------------------------------------------------


def _calls(board: str, card: str, column: str) -> list[tuple[str, str, dict[str, Any] | None]]:
    return [
        ("GET", f"/api/v1/boards/{board}/cards", None),
        ("POST", f"/api/v1/boards/{board}/cards", {"title": "Sneaky"}),
        ("GET", f"/api/v1/boards/{board}/done", None),
        ("GET", f"/api/v1/cards/{card}", None),
        ("PATCH", f"/api/v1/cards/{card}", {"title": "Sneaky"}),
        ("PUT", f"/api/v1/cards/{card}/done", {"done": True}),
        ("POST", f"/api/v1/cards/{card}/move", {"column_id": column}),
        ("PUT", f"/api/v1/cards/{card}/hidden", {"hidden": True}),
        ("POST", f"/api/v1/cards/{card}/next-trip", {"title": "Sneaky"}),
    ]


@pytest.mark.parametrize(
    "who", ["a private board of another member", "shared, not with me", "adult"]
)
def test_a_board_i_cannot_see_answers_as_if_it_were_not_there(family: Server, who: str) -> None:
    robin = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    _sam, sams = sign_up(family, "Sam", "adult")
    if who == "adult":
        board = seed_board(family, quinn, visibility="private")
        viewer = sams
    elif who == "shared, not with me":
        board = seed_board(family, robin, visibility="shared", shared_with=(pat,))
        viewer = quinns
    else:
        board = seed_board(family, robin, visibility="private")
        viewer = quinns
    card = seed_card(family, board, title="Milk", type="trip", items=("a",))
    column = _columns(family, board)[1]
    real = _calls(board, card, column)
    ghost = _calls(new_id(), new_id(), column)
    for (method, url, body), (_, ghost_url, ghost_body) in zip(real, ghost, strict=True):
        got = viewer.request(method, url, json=body)
        expected = viewer.request(method, ghost_url, json=ghost_body)
        assert got.status_code == 404, (method, url)
        assert (got.status_code, got.json()) == (expected.status_code, expected.json()), url
    stored = _row(family, card)
    assert (stored.content["title"], stored.status, stored.position) == ("Milk", "open", 0)
    assert stored.column_id == _columns(family, board)[0]
    with Session(family.app.state.engine) as db:
        assert len(list(db.scalars(select(Card).where(Card.board_id == board)))) == 1
        assert not list(db.scalars(select(CardAssignee)))


def test_an_unknown_card_is_a_plain_404(family: Server) -> None:
    for method, url, body in _calls(new_id(), new_id(), new_id()):
        response = family.client.request(method, url, json=body)
        assert response.status_code == 404, url
        assert response.headers["content-type"].startswith("application/problem+json")


def test_the_cards_need_a_login(family: Server) -> None:
    board = seed_board(family, my_id(family))
    card = seed_card(family, board)
    stranger = TestClient(family.app, base_url="http://testserver")
    for method, url, body in _calls(board, card, new_id()):
        assert stranger.request(method, url, json=body).status_code == 401, url


def test_with_the_switch_off_every_card_route_is_a_404(household: Server) -> None:
    for method, url, body in _calls(new_id(), new_id(), new_id()):
        response = household.client.request(method, url, json=body)
        assert response.status_code == 404 and response.json()["type"].endswith("/feature-off")


# --- live events -------------------------------------------------------------------------------


def test_the_right_people_hear_a_card_change_and_nobody_else(family: Server, heard: Heard) -> None:
    robin = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    everyone = {robin, quinn, pat}
    shared = seed_board(family, robin, visibility="shared", shared_with=(quinn,))
    private = seed_board(family, robin, visibility="private")
    open_board = seed_board(family, robin)
    expect = {shared: {robin, quinn}, private: {robin}, open_board: everyone}
    for board, audience in expect.items():
        heard.clear()
        _todo, _doing, done = _columns(family, board)
        card = _create(family.client, board)
        _move(family.client, card["id"], done)
        family.client.patch(f"/api/v1/cards/{card['id']}", json={"title": "Renamed"})
        assert [kind for kind, *_ in heard] == [
            "card.created",
            "card.moved",
            "card.completed",
            "card.updated",
        ]
        for _kind, data, who in heard:
            assert who == frozenset(audience)
            assert data["board_id"] == board and data["card_id"] == card["id"]
            assert set(data) == {"board_id", "card_id", "column_id"}  # ids only
        assert heard[1][1]["column_id"] == done


def test_the_live_stream_carries_card_events_only_to_those_who_see_the_board(
    family: Server,
) -> None:
    quinn, quinns = sign_up(family, "Quinn")
    pat, pats = sign_up(family, "Pat")
    board = seed_board(family, my_id(family), visibility="shared", shared_with=(quinn,))
    card = seed_card(family, board, title="Milk")
    done = _columns(family, board)[2]
    with (
        running(family) as base,
        listening(base, family.client) as robins,
        listening(base, quinns) as quinns_stream,
        listening(base, pats) as pats_stream,
    ):
        assert next(robins)[0] == next(quinns_stream)[0] == next(pats_stream)[0] == "ready"
        assert _move(family.client, card, done).status_code == 200
        family.app.state.bus.publish("test.end", {}, audience=[my_id(family), quinn, pat])
        for stream in (robins, quinns_stream):
            assert next(stream) == (
                "card.moved",
                {"board_id": board, "card_id": card, "column_id": done},
            )
            assert next(stream)[0] == "card.completed"
            assert next(stream)[0] == "test.end"
        assert next(pats_stream)[0] == "test.end"  # nothing about the board before it


def test_a_hide_is_told_to_my_other_devices_only(family: Server, heard: Heard) -> None:
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    card = seed_card(family, board)
    heard.clear()
    family.client.put(f"/api/v1/cards/{card}/hidden", json={"hidden": True})
    family.client.put(f"/api/v1/cards/{card}/hidden", json={"hidden": True})  # no change, no news
    assert [(kind, who) for kind, _, who in heard] == [("card.pref", frozenset({my_id(family)}))]
    assert quinn not in heard[0][2]
