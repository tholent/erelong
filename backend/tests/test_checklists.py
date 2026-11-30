"""Checklist items: adding, moving, ticking (ADR-019), deleting, who may reach them, who hears."""

from collections.abc import Callable, Iterator

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong.events import EVERYONE
from erelong.models import Card, ChecklistItem
from tests.conftest import Server, my_id, seed_board, seed_card, sign_up
from tests.test_live import listening, running

ITEMS = "/api/v1/cards/{card}/items"
ITEM = "/api/v1/cards/{card}/items/{item}"
TICK = "/api/v1/cards/{card}/items/{item}/checked"


def _list(server: Server, card_id: str) -> list[tuple[str, int, bool]]:
    """(text, position, checked) of the card's items in position order, read from the database."""
    with Session(server.app.state.engine) as db:
        rows = db.scalars(
            select(ChecklistItem)
            .where(ChecklistItem.card_id == card_id)
            .order_by(ChecklistItem.position)
        )
        return [(row.text, row.position, row.checked) for row in rows]


def _ids(server: Server, card_id: str) -> list[str]:
    with Session(server.app.state.engine) as db:
        return list(
            db.scalars(
                select(ChecklistItem.id)
                .where(ChecklistItem.card_id == card_id)
                .order_by(ChecklistItem.position)
            )
        )


def _trip(family: Server, *items: str) -> str:
    board = seed_board(family, my_id(family), name="Errands")
    return seed_card(family, board, title="Shop", type="trip", items=items)


def test_add_appends_by_default_and_returns_the_item(family: Server) -> None:
    card = _trip(family, "Milk")
    response = family.client.post(ITEMS.format(card=card), json={"text": "  Eggs  "})
    assert response.status_code == 201
    body = response.json()
    assert body["text"] == "Eggs"
    assert body["card_id"] == card
    assert body["checked"] is False
    assert body["checked_at"] is None
    assert body["position"] == 1
    assert _list(family, card) == [("Milk", 0, False), ("Eggs", 1, False)]


def test_add_at_a_position_inserts_and_resequences(family: Server) -> None:
    card = _trip(family, "A", "B", "C")
    response = family.client.post(ITEMS.format(card=card), json={"text": "X", "position": 1})
    assert response.json()["position"] == 1
    assert _list(family, card) == [
        ("A", 0, False),
        ("X", 1, False),
        ("B", 2, False),
        ("C", 3, False),
    ]
    at_start = family.client.post(ITEMS.format(card=card), json={"text": "S", "position": 0})
    assert at_start.json()["position"] == 0
    assert [text for text, _, _ in _list(family, card)] == ["S", "A", "X", "B", "C"]


def test_a_position_past_the_end_counts_as_the_end(family: Server) -> None:
    card = _trip(family, "A", "B")
    response = family.client.post(ITEMS.format(card=card), json={"text": "Z", "position": 99})
    assert response.json()["position"] == 2
    assert [position for _, position, _ in _list(family, card)] == [0, 1, 2]


def test_the_first_item_of_an_empty_card(family: Server) -> None:
    card = _trip(family)
    response = family.client.post(ITEMS.format(card=card), json={"text": "Bread", "position": 5})
    assert response.status_code == 201
    assert response.json()["position"] == 0


def test_text_is_trimmed_and_limited(family: Server) -> None:
    card = _trip(family)
    url = ITEMS.format(card=card)
    for bad in ("", "   ", "x" * 201, "line\nbreak", "tab\there", "nul\x00", "bell\x07"):
        response = family.client.post(url, json={"text": bad})
        assert response.status_code == 422, repr(bad)
        assert response.json()["type"].endswith("/invalid-request")
    assert family.client.post(url, json={"text": "x" * 200}).status_code == 201
    assert family.client.post(url, json={"text": " " + "y" * 200 + " "}).status_code == 201
    assert family.client.post(url, json={}).status_code == 422
    assert family.client.post(url, json={"text": "ok", "position": -1}).status_code == 422
    assert family.client.post(url, json={"text": 5}).status_code == 422


def test_a_card_holds_at_most_200_items(family: Server) -> None:
    card = _trip(family, *(f"item {n}" for n in range(200)))
    response = family.client.post(ITEMS.format(card=card), json={"text": "one too many"})
    assert response.status_code == 409
    assert response.json()["type"].endswith("/too-many-items")
    assert len(_list(family, card)) == 200
    # Taking one away makes room again.
    first = _ids(family, card)[0]
    assert family.client.delete(ITEM.format(card=card, item=first)).status_code == 204
    assert (
        family.client.post(ITEMS.format(card=card), json={"text": "now it fits"}).status_code == 201
    )


def test_rename_an_item(family: Server) -> None:
    card = _trip(family, "Mlik", "Eggs")
    first, _ = _ids(family, card)
    response = family.client.patch(ITEM.format(card=card, item=first), json={"text": " Milk "})
    assert response.status_code == 200
    assert response.json()["text"] == "Milk"
    assert response.json()["position"] == 0
    assert [text for text, _, _ in _list(family, card)] == ["Milk", "Eggs"]
    for bad in ("", "x" * 201, "a\nb"):
        assert (
            family.client.patch(ITEM.format(card=card, item=first), json={"text": bad}).status_code
            == 422
        )
    assert (
        family.client.patch(ITEM.format(card=card, item=first), json={"position": -1}).status_code
        == 422
    )


def test_move_an_item_resequences(family: Server) -> None:
    card = _trip(family, "A", "B", "C", "D")
    a, b, c, d = _ids(family, card)
    down = family.client.patch(ITEM.format(card=card, item=a), json={"position": 2})
    assert down.json()["position"] == 2
    assert [(t, p) for t, p, _ in _list(family, card)] == [("B", 0), ("C", 1), ("A", 2), ("D", 3)]
    up = family.client.patch(ITEM.format(card=card, item=d), json={"position": 0})
    assert up.json()["position"] == 0
    assert [(t, p) for t, p, _ in _list(family, card)] == [("D", 0), ("B", 1), ("C", 2), ("A", 3)]
    past = family.client.patch(ITEM.format(card=card, item=d), json={"position": 50})
    assert past.json()["position"] == 3
    assert [t for t, _, _ in _list(family, card)] == ["B", "C", "A", "D"]
    assert b and c  # all four ids were used


def test_rename_and_move_together(family: Server) -> None:
    card = _trip(family, "A", "B")
    a, _ = _ids(family, card)
    response = family.client.patch(
        ITEM.format(card=card, item=a), json={"text": "Z", "position": 1}
    )
    assert (response.json()["text"], response.json()["position"]) == ("Z", 1)
    assert [(t, p) for t, p, _ in _list(family, card)] == [("B", 0), ("Z", 1)]


def test_delete_resequences(family: Server) -> None:
    card = _trip(family, "A", "B", "C")
    _, b, _ = _ids(family, card)
    response = family.client.delete(ITEM.format(card=card, item=b))
    assert response.status_code == 204
    assert response.content == b""
    assert [(t, p) for t, p, _ in _list(family, card)] == [("A", 0), ("C", 1)]
    again = family.client.delete(ITEM.format(card=card, item=b))
    assert again.status_code == 404


def test_a_tick_sets_a_state_and_the_time(family: Server) -> None:
    card = _trip(family, "Milk")
    (item,) = _ids(family, card)
    response = family.client.put(TICK.format(card=card, item=item), json={"checked": True})
    assert response.status_code == 200
    body = response.json()
    assert body["checked"] is True
    assert body["checked_at"] is not None
    assert body["id"] == item
    back = family.client.put(TICK.format(card=card, item=item), json={"checked": False})
    assert back.json()["checked"] is False
    assert back.json()["checked_at"] is None
    assert _list(family, card) == [("Milk", 0, False)]


def test_a_tick_sent_twice_changes_nothing_the_second_time(family: Server) -> None:
    card = _trip(family, "Milk")
    (item,) = _ids(family, card)
    url = TICK.format(card=card, item=item)
    first = family.client.put(url, json={"checked": True}).json()
    second = family.client.put(url, json={"checked": True}).json()
    assert second == first  # the same checked_at: the time of the first
    # The same for unticking an item that is not ticked.
    other = _trip(family, "Eggs")
    (loose,) = _ids(family, other)
    untick = family.client.put(TICK.format(card=other, item=loose), json={"checked": False})
    assert untick.status_code == 200
    assert untick.json()["checked"] is False
    assert untick.json()["checked_at"] is None


def test_the_last_tick_to_arrive_wins(family: Server) -> None:
    card = _trip(family, "Milk")
    (item,) = _ids(family, card)
    url = TICK.format(card=card, item=item)
    for state in (True, False, False, True, True, False):
        response = family.client.put(url, json={"checked": state})
        assert response.json()["checked"] is state
    assert _list(family, card) == [("Milk", 0, False)]


def test_a_tick_needs_a_state_not_a_flip(family: Server) -> None:
    card = _trip(family, "Milk")
    (item,) = _ids(family, card)
    url = TICK.format(card=card, item=item)
    assert family.client.put(url, json={}).status_code == 422
    assert family.client.put(url, json={"checked": "maybe"}).status_code == 422
    assert family.client.post(url).status_code == 405  # there is no "toggle"


def test_ticking_items_leaves_the_card_status_alone(family: Server) -> None:
    card = _trip(family, "Milk", "Eggs")
    for item in _ids(family, card):
        family.client.put(TICK.format(card=card, item=item), json={"checked": True})
    with Session(family.app.state.engine) as db:
        row = db.get_one(Card, card)
        assert row.status == "open"
        assert row.done_at is None


def test_an_item_id_under_the_wrong_card_is_not_found(family: Server) -> None:
    mine = _trip(family, "Milk")
    other = _trip(family, "Eggs")
    (milk,) = _ids(family, mine)
    for method, url, body in (
        ("patch", ITEM.format(card=other, item=milk), {"text": "x"}),
        ("put", TICK.format(card=other, item=milk), {"checked": True}),
        ("delete", ITEM.format(card=other, item=milk), None),
    ):
        response = family.client.request(method, url, json=body)
        assert response.status_code == 404, method
    assert _list(family, mine) == [("Milk", 0, False)]


def test_a_tick_after_the_item_was_deleted_is_a_quiet_404(family: Server) -> None:
    """The phone's queue drops a 404 without a fuss (ADR-019): a tick for a deleted item is not
    an error to show, and it harms nothing."""
    card = _trip(family, "Milk", "Eggs")
    milk, eggs = _ids(family, card)
    assert family.client.delete(ITEM.format(card=card, item=milk)).status_code == 204
    late = family.client.put(TICK.format(card=card, item=milk), json={"checked": True})
    assert late.status_code == 404
    assert late.json()["type"].endswith("/not-found")
    assert _list(family, card) == [("Eggs", 0, False)]
    assert eggs


def test_unknown_ids_are_404(family: Server) -> None:
    card = _trip(family, "Milk")
    (item,) = _ids(family, card)
    nothing = "01HZZZZZZZZZZZZZZZZZZZZZZZ"
    assert family.client.post(ITEMS.format(card=nothing), json={"text": "x"}).status_code == 404
    assert (
        family.client.patch(ITEM.format(card=card, item=nothing), json={"text": "x"}).status_code
        == 404
    )
    assert (
        family.client.put(TICK.format(card=card, item=nothing), json={"checked": True}).status_code
        == 404
    )
    assert family.client.delete(ITEM.format(card=nothing, item=item)).status_code == 404


def test_every_endpoint_is_404_while_the_switch_is_off(
    make_server: Callable[..., Server],
) -> None:
    server = make_server(features="boards")
    response = server.client.post("/api/v1/cards/x/items", json={"text": "x"})
    assert response.status_code == 404
    assert response.json()["type"].endswith("/feature-off")


# -- who may reach a checklist ----------------------------------------------------------------


def _unseen_cards(family: Server) -> tuple[dict[str, str], str]:
    """Cards on three boards Robin (an adult) cannot see: a private board of Quinn, a board Quinn
    shares with Pat only, and Pat's own private board. Returns {label: card id} and one item id
    of the first card."""
    quinn, _ = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    boards = {
        "private": seed_board(family, quinn, visibility="private"),
        "shared-not-me": seed_board(family, quinn, visibility="shared", shared_with=(pat,)),
        "adult-not-owner": seed_board(family, pat, visibility="private"),
    }
    cards = {
        label: seed_card(family, board, type="trip", items=("Milk", "Eggs"))
        for label, board in boards.items()
    }
    return cards, _ids(family, cards["private"])[0]


def _every_endpoint(
    client: TestClient, card: str, item: str
) -> list[tuple[int, dict[str, object]]]:
    calls = (
        client.post(ITEMS.format(card=card), json={"text": "sneaky"}),
        client.patch(ITEM.format(card=card, item=item), json={"text": "sneaky", "position": 0}),
        client.put(TICK.format(card=card, item=item), json={"checked": True}),
        client.delete(ITEM.format(card=card, item=item)),
    )
    return [(call.status_code, call.json()) for call in calls]


def test_a_board_i_cannot_see_answers_exactly_as_one_that_does_not_exist(family: Server) -> None:
    cards, item = _unseen_cards(family)
    nothing = "01HZZZZZZZZZZZZZZZZZZZZZZZ"
    unknown = _every_endpoint(family.client, nothing, item)
    assert {status for status, _ in unknown} == {404}
    for label, card in cards.items():
        assert _every_endpoint(family.client, card, item) == unknown, label
        # And the real item of that very card gets the same answer.
        assert _every_endpoint(family.client, card, _ids(family, card)[0]) == unknown, label
    # Nothing was touched.
    for card in cards.values():
        assert _list(family, card) == [("Milk", 0, False), ("Eggs", 1, False)]


def test_the_owner_and_the_people_it_is_shared_with_can_reach_it(family: Server) -> None:
    quinn, quinns = sign_up(family, "Quinn")
    pat, pats = sign_up(family, "Pat")
    board = seed_board(family, quinn, visibility="shared", shared_with=(pat,))
    card = seed_card(family, board, type="trip", items=("Milk",))
    (item,) = _ids(family, card)
    assert quinns.put(TICK.format(card=card, item=item), json={"checked": True}).status_code == 200
    assert pats.post(ITEMS.format(card=card), json={"text": "Eggs"}).status_code == 201
    assert family.client.post(ITEMS.format(card=card), json={"text": "No"}).status_code == 404


def test_a_member_who_loses_sight_of_the_board_loses_the_checklist(family: Server) -> None:
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, quinn, visibility="private")
    card = seed_card(family, board, items=("Milk",))
    (item,) = _ids(family, card)
    assert quinns.put(TICK.format(card=card, item=item), json={"checked": True}).status_code == 200
    assert (
        family.client.put(TICK.format(card=card, item=item), json={"checked": False}).status_code
        == 404
    )


# -- who hears -------------------------------------------------------------------------------


def _drain_to_marker(
    server: Server, stream: Iterator[tuple[str, dict[str, object]]]
) -> list[tuple[str, dict[str, object]]]:
    """Everything this listener hears up to a marker sent to the whole household."""
    server.app.state.bus.publish("test.marker", {}, audience=EVERYONE)
    heard: list[tuple[str, dict[str, object]]] = []
    for name, data in stream:
        if name == "test.marker":
            return heard
        heard.append((name, data))
    raise AssertionError("the stream ended")


def test_the_household_hears_a_change_to_a_household_board(family: Server) -> None:
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, my_id(family))
    card = seed_card(family, board, type="trip", items=("Milk",))
    (milk,) = _ids(family, card)
    with (
        running(family) as base,
        listening(base, family.client) as robins,
        listening(base, quinns) as quinns_stream,
    ):
        assert next(robins)[0] == next(quinns_stream)[0] == "ready"
        added = family.client.post(ITEMS.format(card=card), json={"text": "Eggs"}).json()
        family.client.patch(ITEM.format(card=card, item=milk), json={"text": "Oat milk"})
        family.client.put(TICK.format(card=card, item=milk), json={"checked": True})
        family.client.put(TICK.format(card=card, item=milk), json={"checked": True})  # no news
        family.client.put(TICK.format(card=card, item=milk), json={"checked": False})
        family.client.delete(ITEM.format(card=card, item=added["id"]))
        want = [
            ("item.created", {"board_id": board, "card_id": card, "item_id": added["id"]}),
            ("item.updated", {"board_id": board, "card_id": card, "item_id": milk}),
            (
                "checklist.item_checked",
                {"board_id": board, "card_id": card, "item_id": milk, "checked": True},
            ),
            (
                "checklist.item_checked",
                {"board_id": board, "card_id": card, "item_id": milk, "checked": False},
            ),
            ("item.deleted", {"board_id": board, "card_id": card, "item_id": added["id"]}),
        ]
        assert _drain_to_marker(family, robins) == want
        assert _drain_to_marker(family, quinns_stream) == want
    assert quinn


def test_only_people_who_can_see_the_board_hear_it(family: Server) -> None:
    quinn, quinns = sign_up(family, "Quinn")
    pat, pats = sign_up(family, "Pat")
    board = seed_board(family, quinn, visibility="shared", shared_with=(pat,))
    card = seed_card(family, board, items=("Milk",))
    (milk,) = _ids(family, card)
    with (
        running(family) as base,
        listening(base, family.client) as robins,  # an adult, but not on this board
        listening(base, quinns) as quinns_stream,
        listening(base, pats) as pats_stream,
    ):
        assert next(robins)[0] == next(quinns_stream)[0] == next(pats_stream)[0] == "ready"
        assert (
            quinns.put(TICK.format(card=card, item=milk), json={"checked": True}).status_code == 200
        )
        assert pats.post(ITEMS.format(card=card), json={"text": "Eggs"}).status_code == 201
        assert [name for name, _ in _drain_to_marker(family, quinns_stream)] == [
            "checklist.item_checked",
            "item.created",
        ]
        assert [name for name, _ in _drain_to_marker(family, pats_stream)] == [
            "checklist.item_checked",
            "item.created",
        ]
        assert _drain_to_marker(family, robins) == []
