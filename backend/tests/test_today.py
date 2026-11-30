"""Today (ADR-023): the caller's own open cards, due soonest first, then newest."""

from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from erelong.models import (
    Board,
    BoardPref,
    BoardShare,
    Card,
    CardAssignee,
    CardHide,
    ChecklistItem,
)
from erelong.timeutil import utcnow
from erelong.today import order_for_today
from tests.conftest import Server, my_id, new_client, seed_board, seed_card, sign_up

TODAY = "/api/v1/today"
NOW = utcnow()
HOUR = timedelta(hours=1)


def _created(server: Server, card_id: str, when: datetime) -> None:
    """Pins a card's creation time, so the order does not depend on the clock."""
    with Session(server.app.state.engine) as db:
        db.execute(update(Card).where(Card.id == card_id).values(created_at=when))
        db.commit()


def _titles(server: Server, client: object = None, query: str = "") -> list[str]:
    caller = client or server.client
    response = caller.get(TODAY + query)  # type: ignore[attr-defined]
    assert response.status_code == 200, response.text
    return [card["title"] for card in response.json()["cards"]]


def _card(
    server: Server,
    board: str,
    me: str,
    title: str,
    *,
    due: timedelta | None = None,
    age: int = 0,
    **options: object,
) -> str:
    """An open card assigned to ``me``, due ``due`` from now, created ``age`` hours ago."""
    card = seed_card(
        server,
        board,
        title=title,
        assignees=(me,),
        due_at=None if due is None else NOW + due,
        **options,  # type: ignore[arg-type]
    )
    _created(server, card, NOW - age * HOUR)
    return card


# -- the order, as a function ----------------------------------------------------------------


def _bare(id: str, *, due: timedelta | None, age: int) -> Card:
    return Card(id=id, due_at=None if due is None else NOW + due, created_at=NOW - age * HOUR)


def test_the_order_puts_dated_cards_first_soonest_first_then_undated_newest_first() -> None:
    cards = [
        _bare("undated-old", due=None, age=9),
        _bare("future-far", due=timedelta(days=9), age=1),
        _bare("undated-new", due=None, age=1),
        _bare("overdue", due=-timedelta(days=2), age=5),
        _bare("future-near", due=timedelta(days=1), age=5),
        _bare("overdue-more", due=-timedelta(days=7), age=2),
    ]
    assert [card.id for card in order_for_today(cards)] == [
        "overdue-more",
        "overdue",
        "future-near",
        "future-far",
        "undated-new",
        "undated-old",
    ]


def test_the_order_breaks_ties_by_newest_created_then_id() -> None:
    due = timedelta(days=1)
    cards = [
        _bare("a", due=due, age=5),
        _bare("c", due=due, age=1),
        _bare("b", due=due, age=1),
        _bare("x", due=None, age=3),
        _bare("z", due=None, age=3),
        _bare("y", due=None, age=2),
    ]
    assert [card.id for card in order_for_today(cards)] == ["c", "b", "a", "y", "z", "x"]


def test_the_order_does_not_depend_on_the_order_it_is_given() -> None:
    cards = [_bare(f"card-{n}", due=None if n % 2 else timedelta(days=n), age=n) for n in range(8)]
    expected = [card.id for card in order_for_today(cards)]
    assert [card.id for card in order_for_today(cards[::-1])] == expected
    assert order_for_today([]) == []
    assert [card.id for card in cards] == [
        f"card-{n}" for n in range(8)
    ]  # the input is not changed


# -- the endpoint -----------------------------------------------------------------------------


def test_today_is_in_the_m1_order(family: Server) -> None:
    me = my_id(family)
    board = seed_board(family, me)
    _card(family, board, me, "undated old", age=9)
    _card(family, board, me, "future", due=timedelta(days=3), age=1)
    _card(family, board, me, "undated new", age=1)
    _card(family, board, me, "overdue", due=-timedelta(days=1), age=4)
    _card(family, board, me, "due soon", due=timedelta(hours=2), age=2)
    assert _titles(family) == ["overdue", "due soon", "future", "undated new", "undated old"]


def test_a_card_carries_what_the_client_needs(family: Server) -> None:
    me = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, me, name="Errands")
    card = seed_card(
        family,
        board,
        title="Shop",
        type="trip",
        assignees=(quinn, me),
        due_at=NOW - HOUR,
        items=("Milk", "Eggs", "Bread"),
    )
    with Session(family.app.state.engine) as db:
        db.execute(
            update(ChecklistItem)
            .where(ChecklistItem.card_id == card, ChecklistItem.text.in_(("Milk", "Eggs")))
            .values(checked=True, checked_at=NOW)
        )
        column = db.get_one(Card, card).column_id
        db.commit()
    body = family.client.get(TODAY).json()
    assert body == {
        "cards": [
            {
                "id": card,
                "board_id": board,
                "board_name": "Errands",
                "column_id": column,
                "type": "trip",
                "title": "Shop",
                "due_at": body["cards"][0]["due_at"],
                "overdue": True,
                "assignee_ids": sorted((quinn, me)),
                "items_total": 3,
                "items_checked": 2,
            }
        ],
        "total": 1,
        "shown": 1,
        "more": False,
    }
    assert datetime.fromisoformat(body["cards"][0]["due_at"]) == NOW - HOUR


def test_overdue_is_only_for_a_due_date_that_has_passed(family: Server) -> None:
    me = my_id(family)
    board = seed_board(family, me)
    _card(family, board, me, "past", due=-HOUR)
    _card(family, board, me, "future", due=HOUR)
    _card(family, board, me, "none")
    cards = {card["title"]: card for card in family.client.get(TODAY).json()["cards"]}
    assert cards["past"]["overdue"] is True
    assert cards["future"]["overdue"] is False
    assert cards["none"]["overdue"] is False
    assert cards["none"]["due_at"] is None
    assert cards["none"]["items_total"] == cards["none"]["items_checked"] == 0


def test_seven_are_shown_and_show_more_is_a_bigger_limit(family: Server) -> None:
    me = my_id(family)
    board = seed_board(family, me)
    for n in range(10):
        _card(family, board, me, f"card {n}", age=n)
    body = family.client.get(TODAY).json()
    assert (body["total"], body["shown"], body["more"]) == (10, 7, True)
    assert [card["title"] for card in body["cards"]] == [f"card {n}" for n in range(7)]
    wider = family.client.get(TODAY, params={"limit": 9}).json()
    assert (wider["total"], wider["shown"], wider["more"]) == (10, 9, True)
    everything = family.client.get(TODAY, params={"limit": 100}).json()
    assert (everything["total"], everything["shown"], everything["more"]) == (10, 10, False)
    assert [card["title"] for card in everything["cards"]] == [f"card {n}" for n in range(10)]


def test_exactly_seven_has_no_more(family: Server) -> None:
    me = my_id(family)
    board = seed_board(family, me)
    for n in range(7):
        _card(family, board, me, f"card {n}", age=n)
    body = family.client.get(TODAY).json()
    assert (body["total"], body["shown"], body["more"]) == (7, 7, False)


def test_limit_one_shows_the_first_and_counts_the_rest(family: Server) -> None:
    me = my_id(family)
    board = seed_board(family, me)
    _card(family, board, me, "first", due=HOUR)
    _card(family, board, me, "second")
    body = family.client.get(TODAY, params={"limit": 1}).json()
    assert [card["title"] for card in body["cards"]] == ["first"]
    assert (body["total"], body["shown"], body["more"]) == (2, 1, True)


def test_an_empty_today(family: Server) -> None:
    assert family.client.get(TODAY).json() == {"cards": [], "total": 0, "shown": 0, "more": False}


def test_the_limit_must_be_1_to_100(family: Server) -> None:
    for bad in (0, 101, -1, "many"):
        response = family.client.get(TODAY, params={"limit": bad})
        assert response.status_code == 422, bad
        assert response.json()["type"].endswith("/invalid-request")
    assert family.client.get(TODAY, params={"limit": 1}).status_code == 200
    assert family.client.get(TODAY, params={"limit": 100}).status_code == 200


def test_only_my_cards(family: Server) -> None:
    me = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, me)
    _card(family, board, me, "mine")
    _card(family, board, quinn, "quinn's")
    seed_card(family, board, title="nobody's")
    seed_card(family, board, title="both", assignees=(me, quinn))
    assert sorted(_titles(family)) == ["both", "mine"]
    assert sorted(_titles(family, quinns)) == ["both", "quinn's"]


def test_cards_that_are_done_are_left_out(family: Server) -> None:
    me = my_id(family)
    board = seed_board(family, me)
    _card(family, board, me, "open")
    _card(family, board, me, "finished", column=2)  # the 'done' column
    with Session(family.app.state.engine) as db:
        assert db.query(Card).filter(Card.status == "done").count() == 1
    assert _titles(family) == ["open"]


def test_a_card_on_a_private_board_of_another_is_never_shown(family: Server) -> None:
    me = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, quinn, visibility="private")
    _card(family, board, quinn, "quinn's secret")
    _card(family, board, me, "assigned to me by a stale row")
    assert _titles(family) == []  # Robin is an adult, and still cannot see it
    assert _titles(family, quinns) == ["quinn's secret"]


def test_a_board_shared_with_others_but_not_me_is_never_shown(family: Server) -> None:
    me = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    board = seed_board(family, quinn, visibility="shared", shared_with=(pat,))
    _card(family, board, me, "stale")
    assert _titles(family) == []


def test_a_board_that_was_unshared_vanishes_even_with_a_stale_assignment(family: Server) -> None:
    me = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, quinn, visibility="shared", shared_with=(me,))
    _card(family, board, me, "while shared")
    _card(family, board, quinn, "quinn's own")
    assert _titles(family) == ["while shared"]
    with Session(family.app.state.engine) as db:
        db.execute(delete(BoardShare).where(BoardShare.board_id == board))  # the assignee row stays
        db.commit()
        assert db.query(CardAssignee).filter(CardAssignee.member_id == me).count() == 1
    assert _titles(family) == []
    assert _titles(family, quinns) == ["quinn's own"]


def test_a_board_made_private_after_the_assignment_vanishes(family: Server) -> None:
    me = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    board = seed_board(family, quinn)
    _card(family, board, me, "was visible")
    assert _titles(family) == ["was visible"]
    with Session(family.app.state.engine) as db:
        db.execute(update(Board).where(Board.id == board).values(visibility="private"))
        db.commit()
    assert _titles(family) == []


def test_a_hidden_card_is_left_out_for_me_only(family: Server) -> None:
    me = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    board = seed_board(family, me)
    card = seed_card(family, board, title="both", assignees=(me, quinn))
    seed_card(family, board, title="plain", assignees=(me, quinn))
    with Session(family.app.state.engine) as db:
        db.add(CardHide(card_id=card, member_id=me))
        db.commit()
    assert _titles(family) == ["plain"]
    result = family.client.get(TODAY).json()
    assert result["total"] == 1
    assert sorted(_titles(family, quinns)) == ["both", "plain"]


def test_a_hidden_board_is_left_out_for_me_only(family: Server) -> None:
    me = my_id(family)
    quinn, quinns = sign_up(family, "Quinn")
    hidden = seed_board(family, me, name="Hidden")
    shown = seed_board(family, me, name="Shown")
    _card(family, hidden, me, "on the hidden board")
    seed_card(family, hidden, title="shared card", assignees=(me, quinn))
    _card(family, shown, me, "on the shown board")
    with Session(family.app.state.engine) as db:
        db.add(BoardPref(board_id=hidden, member_id=me, hidden=True))
        db.add(BoardPref(board_id=shown, member_id=me, hidden=False, view="checklist"))
        db.commit()
    assert _titles(family) == ["on the shown board"]
    assert sorted(_titles(family, quinns)) == ["shared card"]


def test_cards_from_every_board_i_can_see_come_together(family: Server) -> None:
    me = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    _card(family, seed_board(family, me, visibility="private", name="Mine"), me, "a", age=1)
    _card(family, seed_board(family, quinn, name="Everyone"), me, "b", age=2)
    _card(
        family,
        seed_board(family, quinn, visibility="shared", shared_with=(me,), name="Shared"),
        me,
        "c",
        age=3,
    )
    cards = family.client.get(TODAY).json()["cards"]
    assert [(card["title"], card["board_name"]) for card in cards] == [
        ("a", "Mine"),
        ("b", "Everyone"),
        ("c", "Shared"),
    ]


def test_today_needs_a_login(family: Server) -> None:
    assert new_client(family).get(TODAY).status_code == 401


def test_today_is_404_while_its_switch_is_off(make_server: Callable[..., Server]) -> None:
    server = make_server(features="boards,cards")
    response = server.client.get(TODAY)
    assert response.status_code == 404
    assert response.json()["type"].endswith("/feature-off")
