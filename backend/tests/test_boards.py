"""Boards: who sees them, sharing, columns, and each member's own hide and view (M1)."""

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from itertools import count

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong.events import EVERYONE
from erelong.models import BoardPref, BoardShare, Card, CardAssignee
from tests.conftest import Server, add_member, my_id, new_client, seed_board, seed_card, sign_up
from tests.test_live import listening, running

API = "/api/v1"
MADE_UP = "01HZZZZZZZZZZZZZZZZZZZZZZZ"


@dataclass
class Folks:
    """Robin (an adult, the signed-in browser of ``family``), Quinn and Pat (members), Sam (an
    adult) and Lee, who has been added but has not joined yet."""

    robin: TestClient
    quinn: TestClient
    pat: TestClient
    sam: TestClient
    ids: dict[str, str]


@pytest.fixture
def folks(family: Server) -> Folks:
    ids = {"robin": my_id(family)}
    quinn_id, quinn = sign_up(family, "Quinn")
    pat_id, pat = sign_up(family, "Pat")
    sam_id, sam = sign_up(family, "Sam", "adult")
    lee, _ = add_member(family, "Lee")
    ids |= {"quinn": quinn_id, "pat": pat_id, "sam": sam_id, "lee": str(lee["id"])}
    return Folks(family.client, quinn, pat, sam, ids)


def make(client: TestClient, name: str = "Garden", **fields: object) -> dict[str, object]:
    response = client.post(f"{API}/boards", json={"name": name, **fields})
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def names_of(response_json: list[dict[str, object]]) -> list[object]:
    return [board["name"] for board in response_json]


# ---- making and reading boards ------------------------------------------------------------


def test_a_new_board_is_a_household_kanban_with_three_columns(folks: Folks) -> None:
    board = make(folks.quinn)
    assert board["kind"] == "kanban"
    assert board["visibility"] == "household"
    assert board["owner_id"] == folks.ids["quinn"]
    assert board["mine"] is True
    assert board["view"] == "cards"
    assert board["hidden"] is False
    assert board["label"] == "Everyone"
    columns = board["columns"]
    assert isinstance(columns, list)
    assert [(c["name"], c["position"], c["is_done"]) for c in columns] == [
        ("To do", 0, False),
        ("Doing", 1, False),
        ("Done", 2, True),
    ]
    assert all(c["board_id"] == board["id"] for c in columns)
    assert folks.pat.get(f"{API}/boards/{board['id']}").json()["mine"] is False


def test_a_lists_board_has_the_same_columns_and_opens_as_a_checklist(folks: Folks) -> None:
    board = make(folks.robin, "Packing", kind="lists")
    assert board["view"] == "checklist"
    columns = board["columns"]
    assert isinstance(columns, list)
    assert [c["name"] for c in columns] == ["To do", "Doing", "Done"]
    assert columns[2]["is_done"] is True


def test_both_roles_may_make_a_board(folks: Folks) -> None:
    make(folks.robin, "Adults' board")
    make(folks.quinn, "Child's board")


def test_the_board_detail_is_the_board_with_columns_in_order(folks: Folks) -> None:
    made = make(folks.robin)
    detail = folks.robin.get(f"{API}/boards/{made['id']}").json()
    assert detail == made
    assert folks.robin.get(f"{API}/boards").json()[0] == {
        key: value for key, value in made.items() if key != "columns"
    }


def test_boards_are_listed_oldest_first(folks: Folks) -> None:
    for name in ("One", "Two", "Three"):
        make(folks.robin, name)
    assert names_of(folks.quinn.get(f"{API}/boards").json()) == ["One", "Two", "Three"]


@pytest.mark.parametrize(
    "fields",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 101},
        {"name": "Ok", "kind": "wall"},
        {"name": "Ok", "visibility": "public"},
        {"name": "Ok", "shared_with": "Quinn"},
        {"name": "Ok", "shared_with": ["x"] * 201},
        {},
    ],
)
def test_bad_board_input_is_refused(folks: Folks, fields: dict[str, object]) -> None:
    response = folks.robin.post(f"{API}/boards", json=fields)
    assert response.status_code == 422
    assert folks.robin.get(f"{API}/boards").json() == []


def test_sharing_must_name_other_members_of_the_household(folks: Folks) -> None:
    quinn = folks.ids["quinn"]
    bad: list[dict[str, object]] = [
        {"visibility": "shared", "shared_with": [MADE_UP]},
        {"visibility": "shared", "shared_with": [quinn, MADE_UP]},
        {"visibility": "shared", "shared_with": [folks.ids["robin"]]},  # the owner
        {"visibility": "shared", "shared_with": []},
        {"visibility": "shared"},
        {"visibility": "household", "shared_with": [quinn]},
        {"visibility": "private", "shared_with": [quinn]},
    ]
    for fields in bad:
        response = folks.robin.post(f"{API}/boards", json={"name": "Trip", **fields})
        assert response.status_code == 422, fields
        assert response.json()["type"].endswith("/bad-sharing"), fields
    assert folks.robin.get(f"{API}/boards").json() == []


def test_a_board_may_be_shared_with_someone_who_has_not_joined_yet(folks: Folks) -> None:
    board = make(folks.robin, visibility="shared", shared_with=[folks.ids["lee"]])
    assert [p["name"] for p in board["sees"]] == ["Robin", "Lee"]  # type: ignore[attr-defined]


def test_the_same_person_named_twice_is_shared_with_once(folks: Folks) -> None:
    quinn = folks.ids["quinn"]
    board = make(folks.robin, visibility="shared", shared_with=[quinn, quinn])
    assert board["label"] == "Shared with Quinn"


# ---- who sees what ------------------------------------------------------------------------


def test_each_visibility_is_seen_by_the_right_people(folks: Folks, family: Server) -> None:
    ids = folks.ids
    household = make(folks.quinn, "Household", visibility="household")["id"]
    private = make(folks.quinn, "Private", visibility="private")["id"]
    shared = make(folks.quinn, "Shared", visibility="shared", shared_with=[ids["pat"]])["id"]

    def seen(client: TestClient) -> list[object]:
        return names_of(client.get(f"{API}/boards").json())

    assert seen(folks.quinn) == ["Household", "Private", "Shared"]
    assert seen(folks.pat) == ["Household", "Shared"]
    assert seen(folks.robin) == ["Household"]  # an adult sees no more than anyone
    assert seen(folks.sam) == ["Household"]

    for client, allowed in (
        (folks.quinn, {household, private, shared}),
        (folks.pat, {household, shared}),
        (folks.robin, {household}),
        (folks.sam, {household}),
    ):
        for board_id in (household, private, shared):
            code = client.get(f"{API}/boards/{board_id}").status_code
            assert code == (200 if board_id in allowed else 404), (board_id, allowed)


def test_what_an_unseen_board_answers_is_what_a_made_up_one_does(folks: Folks) -> None:
    private = make(folks.quinn, visibility="private")["id"]
    shared = make(folks.quinn, visibility="shared", shared_with=[folks.ids["pat"]])["id"]
    for client in (folks.robin, folks.sam):  # an adult too
        unseen = client.get(f"{API}/boards/{private}")
        assert unseen.status_code == 404
        assert unseen.json() == client.get(f"{API}/boards/{MADE_UP}").json()
        assert client.get(f"{API}/boards/{shared}").json() == unseen.json()


def test_a_board_lists_who_can_see_it_owner_first_then_by_name(folks: Folks) -> None:
    ids = folks.ids
    household = make(folks.quinn, visibility="household")
    assert [p["name"] for p in household["sees"]] == ["Quinn", "Lee", "Pat", "Robin", "Sam"]  # type: ignore[attr-defined]
    private = make(folks.quinn, visibility="private")
    assert private["sees"] == [{"id": ids["quinn"], "name": "Quinn"}]
    shared = make(folks.quinn, visibility="shared", shared_with=[ids["sam"], ids["pat"]])
    assert [p["name"] for p in shared["sees"]] == ["Quinn", "Pat", "Sam"]  # type: ignore[attr-defined]
    # a sharee is told the same list
    assert folks.pat.get(f"{API}/boards/{shared['id']}").json()["sees"] == shared["sees"]


def test_the_label_is_put_from_the_point_of_view_of_whoever_asks(folks: Folks) -> None:
    ids = folks.ids

    def label(client: TestClient, board_id: object) -> str:
        return str(client.get(f"{API}/boards/{board_id}").json()["label"])

    household = make(folks.quinn, visibility="household")["id"]
    private = make(folks.quinn, visibility="private")["id"]
    one = make(folks.quinn, visibility="shared", shared_with=[ids["pat"]])["id"]
    two = make(folks.quinn, visibility="shared", shared_with=[ids["pat"], ids["robin"]])["id"]
    three = make(
        folks.quinn, visibility="shared", shared_with=[ids["pat"], ids["robin"], ids["sam"]]
    )["id"]

    assert label(folks.quinn, household) == label(folks.pat, household) == "Everyone"
    assert label(folks.quinn, private) == "Only me"
    assert label(folks.quinn, one) == "Shared with Pat"
    assert label(folks.pat, one) == "Shared with Quinn"  # the owner counts as one of the others
    assert label(folks.quinn, two) == "Shared with Pat and Robin"
    assert label(folks.pat, two) == "Shared with Quinn and Robin"
    assert label(folks.robin, two) == "Shared with Quinn and Pat"
    assert label(folks.quinn, three) == "Shared with Pat, Robin and Sam"
    assert label(folks.sam, three) == "Shared with Quinn, Pat and Robin"


# ---- changing a board ---------------------------------------------------------------------


def test_the_owner_renames_a_board_and_changes_its_kind(folks: Folks) -> None:
    board = make(folks.quinn, "Garden")
    response = folks.quinn.patch(
        f"{API}/boards/{board['id']}", json={"name": "Allotment", "kind": "lists"}
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Allotment"
    assert response.json()["kind"] == "lists"
    assert response.json()["view"] == "checklist"
    assert "columns" not in response.json()
    assert folks.pat.get(f"{API}/boards/{board['id']}").json()["name"] == "Allotment"


def test_only_the_owner_changes_a_board_and_others_are_told_which_way(folks: Folks) -> None:
    ids = folks.ids
    household = make(folks.quinn, visibility="household")["id"]
    private = make(folks.quinn, visibility="private")["id"]
    shared = make(folks.quinn, visibility="shared", shared_with=[ids["pat"]])["id"]
    made_up = folks.pat.patch(f"{API}/boards/{MADE_UP}", json={"name": "No"})
    assert made_up.status_code == 404

    # can see it, is not the owner (an adult too): 403
    for client, board_id in (
        (folks.pat, household),
        (folks.robin, household),
        (folks.pat, shared),
    ):
        response = client.patch(f"{API}/boards/{board_id}", json={"name": "Mine now"})
        assert response.status_code == 403
        assert response.json()["type"].endswith("/owner-only")
    # cannot see it: 404, the same body as for a board that is not there
    for client, board_id in ((folks.pat, private), (folks.robin, private), (folks.sam, shared)):
        response = client.patch(f"{API}/boards/{board_id}", json={"name": "Mine now"})
        assert response.status_code == 404
        assert response.json() == made_up.json()
    assert folks.quinn.get(f"{API}/boards/{household}").json()["name"] == "Garden"


def test_the_owner_can_not_be_changed_and_the_input_is_checked(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    for fields in ({"name": ""}, {"name": "x" * 101}, {"kind": "wall"}, {"visibility": "all"}):
        assert folks.quinn.patch(f"{API}/boards/{board}", json=fields).status_code == 422
    # an owner field is not part of the shape and changes nothing
    folks.quinn.patch(f"{API}/boards/{board}", json={"owner_id": folks.ids["pat"]})
    assert folks.quinn.get(f"{API}/boards/{board}").json()["owner_id"] == folks.ids["quinn"]


def test_sharing_rules_when_a_board_is_changed(folks: Folks) -> None:
    ids = folks.ids
    household = make(folks.quinn)["id"]
    shared = make(folks.quinn, visibility="shared", shared_with=[ids["pat"]])["id"]
    bad = [
        (household, {"visibility": "shared"}),  # no one named
        (household, {"visibility": "shared", "shared_with": []}),
        (household, {"visibility": "shared", "shared_with": [MADE_UP]}),
        (household, {"visibility": "shared", "shared_with": [ids["quinn"]]}),  # the owner
        (household, {"shared_with": [ids["pat"]]}),  # stays household
        (household, {"visibility": "private", "shared_with": [ids["pat"]]}),
        (shared, {"visibility": "household", "shared_with": [ids["pat"]]}),
        (shared, {"shared_with": []}),  # would share it with nobody
        (shared, {"shared_with": [MADE_UP]}),
        (shared, {"visibility": "shared", "shared_with": [ids["quinn"]]}),
    ]
    for board_id, fields in bad:
        response = folks.quinn.patch(f"{API}/boards/{board_id}", json=fields)
        assert response.status_code == 422, fields
        assert response.json()["type"].endswith("/bad-sharing"), fields
    # nothing changed
    assert folks.quinn.get(f"{API}/boards/{household}").json()["visibility"] == "household"
    assert folks.quinn.get(f"{API}/boards/{shared}").json()["label"] == "Shared with Pat"


def share_rows(server: Server, board_id: object) -> set[str]:
    with Session(server.app.state.engine) as db:
        return set(db.scalars(select(BoardShare.member_id).where(BoardShare.board_id == board_id)))


def test_changing_who_a_board_is_shared_with(folks: Folks, family: Server) -> None:
    ids = folks.ids
    board = make(folks.quinn, visibility="shared", shared_with=[ids["pat"]])["id"]
    # the list alone replaces the list
    response = folks.quinn.patch(f"{API}/boards/{board}", json={"shared_with": [ids["robin"]]})
    assert response.status_code == 200
    assert response.json()["label"] == "Shared with Robin"
    assert share_rows(family, board) == {ids["robin"]}
    # saying "shared" again with no list keeps it
    folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "shared"})
    assert share_rows(family, board) == {ids["robin"]}
    # household -> shared -> household clears the list
    folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "household"})
    assert share_rows(family, board) == set()
    assert folks.pat.get(f"{API}/boards/{board}").status_code == 200
    folks.quinn.patch(
        f"{API}/boards/{board}", json={"visibility": "shared", "shared_with": [ids["sam"]]}
    )
    assert share_rows(family, board) == {ids["sam"]}
    folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "private", "shared_with": []})
    assert share_rows(family, board) == set()


def test_losing_sight_removes_the_board_everywhere_for_exactly_those_people(
    folks: Folks, family: Server
) -> None:
    ids = folks.ids
    # household -> private: everyone but the owner loses it
    board = make(folks.quinn, "Garden")["id"]
    folks.pat.put(f"{API}/boards/{board}/hidden", json={"hidden": True})
    folks.pat.put(f"{API}/boards/{board}/view", json={"view": "checklist"})
    folks.robin.put(f"{API}/boards/{board}/hidden", json={"hidden": True})
    folks.quinn.put(f"{API}/boards/{board}/view", json={"view": "checklist"})
    assert (
        folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "private"}).status_code
        == 200
    )
    for client in (folks.pat, folks.robin, folks.sam):
        assert names_of(client.get(f"{API}/boards?include_hidden=true").json()) == []
        assert client.get(f"{API}/boards/{board}").status_code == 404
    assert (
        folks.quinn.get(f"{API}/boards/{board}").json()["view"] == "checklist"
    )  # the owner keeps theirs
    with Session(family.app.state.engine) as db:
        rows = db.scalars(select(BoardPref).where(BoardPref.board_id == board)).all()
    assert [row.member_id for row in rows] == [ids["quinn"]]

    # un-sharing one person: only they lose it
    shared = make(folks.quinn, "Trip", visibility="shared", shared_with=[ids["pat"], ids["robin"]])[
        "id"
    ]
    folks.pat.put(f"{API}/boards/{shared}/hidden", json={"hidden": True})
    folks.robin.put(f"{API}/boards/{shared}/hidden", json={"hidden": True})
    folks.quinn.patch(f"{API}/boards/{shared}", json={"shared_with": [ids["robin"]]})
    assert folks.pat.get(f"{API}/boards/{shared}").status_code == 404
    assert "Trip" not in names_of(folks.pat.get(f"{API}/boards?include_hidden=true").json())
    assert folks.robin.get(f"{API}/boards/{shared}").json()["hidden"] is True  # Robin kept theirs
    with Session(family.app.state.engine) as db:
        rows = db.scalars(select(BoardPref).where(BoardPref.board_id == shared)).all()
    assert [row.member_id for row in rows] == [ids["robin"]]

    # a shared board made private takes it from the sharees
    folks.quinn.patch(f"{API}/boards/{shared}", json={"visibility": "private"})
    assert folks.robin.get(f"{API}/boards/{shared}").status_code == 404


def test_someone_who_loses_a_board_loses_their_cards_on_it(folks: Folks, family: Server) -> None:
    ids = folks.ids
    board = seed_board(family, ids["quinn"])
    card = seed_card(family, board, assignees=(ids["pat"], ids["quinn"]))
    folks.quinn.patch(
        f"{API}/boards/{board}", json={"visibility": "shared", "shared_with": [ids["robin"]]}
    )
    with Session(family.app.state.engine) as db:
        left = set(db.scalars(select(CardAssignee.member_id).where(CardAssignee.card_id == card)))
    assert left == {ids["quinn"]}


# ---- my own settings ----------------------------------------------------------------------


def test_hide_for_me_hides_only_for_the_one_who_asked(folks: Folks) -> None:
    board = make(folks.quinn, "Garden")["id"]
    other = make(folks.quinn, "Pond")["id"]
    response = folks.pat.put(f"{API}/boards/{board}/hidden", json={"hidden": True})
    assert response.status_code == 200
    assert response.json()["hidden"] is True
    assert names_of(folks.pat.get(f"{API}/boards").json()) == ["Pond"]
    assert names_of(folks.pat.get(f"{API}/boards?include_hidden=true").json()) == ["Garden", "Pond"]
    assert folks.pat.get(f"{API}/boards/{board}").json()["hidden"] is True
    assert names_of(folks.quinn.get(f"{API}/boards").json()) == ["Garden", "Pond"]  # not Quinn
    assert folks.robin.get(f"{API}/boards/{board}").json()["hidden"] is False
    # twice is the same as once, and it can be undone
    assert folks.pat.put(f"{API}/boards/{board}/hidden", json={"hidden": True}).status_code == 200
    assert (
        folks.pat.put(f"{API}/boards/{board}/hidden", json={"hidden": False}).json()["hidden"]
        is False
    )
    assert names_of(folks.pat.get(f"{API}/boards").json()) == ["Garden", "Pond"]
    assert other  # silence the unused name


def test_an_owner_may_hide_their_own_board_and_it_stays_visible_to_others(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    folks.quinn.put(f"{API}/boards/{board}/hidden", json={"hidden": True})
    assert folks.quinn.get(f"{API}/boards").json() == []
    assert len(folks.pat.get(f"{API}/boards").json()) == 1


def test_each_person_chooses_their_own_view(folks: Folks) -> None:
    board = make(folks.quinn, kind="kanban")["id"]
    lists = make(folks.quinn, "Packing", kind="lists")["id"]
    assert folks.pat.get(f"{API}/boards/{board}").json()["view"] == "cards"
    response = folks.pat.put(f"{API}/boards/{board}/view", json={"view": "checklist"})
    assert response.status_code == 200
    assert response.json()["view"] == "checklist"
    assert folks.pat.get(f"{API}/boards/{board}").json()["view"] == "checklist"
    assert folks.quinn.get(f"{API}/boards/{board}").json()["view"] == "cards"
    assert (
        folks.pat.put(f"{API}/boards/{lists}/view", json={"view": "cards"}).json()["view"]
        == "cards"
    )
    # null goes back to what the board's kind gives
    assert (
        folks.pat.put(f"{API}/boards/{board}/view", json={"view": None}).json()["view"] == "cards"
    )
    assert (
        folks.pat.put(f"{API}/boards/{lists}/view", json={"view": None}).json()["view"]
        == "checklist"
    )
    # a view and a hide do not undo each other
    folks.pat.put(f"{API}/boards/{board}/view", json={"view": "checklist"})
    folks.pat.put(f"{API}/boards/{board}/hidden", json={"hidden": True})
    detail = folks.pat.get(f"{API}/boards/{board}").json()
    assert (detail["view"], detail["hidden"]) == ("checklist", True)


def test_a_bad_view_or_hide_is_refused(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    for body in ({}, {"view": "wall"}, {"view": 3}):
        assert folks.pat.put(f"{API}/boards/{board}/view", json=body).status_code == 422
    for body in ({}, {"hidden": "maybe"}):
        assert folks.pat.put(f"{API}/boards/{board}/hidden", json=body).status_code == 422


# ---- columns ------------------------------------------------------------------------------


def column_names(client: TestClient, board_id: object) -> list[tuple[str, int]]:
    columns = client.get(f"{API}/boards/{board_id}").json()["columns"]
    assert [c["position"] for c in columns] == list(range(len(columns)))
    return [(c["name"], c["position"]) for c in columns]


def test_a_column_is_added_at_the_end_by_anyone_who_can_see_the_board(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    response = folks.pat.post(f"{API}/boards/{board}/columns", json={"name": "Waiting"})
    assert response.status_code == 201
    assert response.json()["name"] == "Waiting"
    assert response.json()["position"] == 3
    assert response.json()["is_done"] is False
    assert response.json()["board_id"] == board
    assert column_names(folks.quinn, board)[-1] == ("Waiting", 3)


def test_a_board_has_one_done_column_at_most(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    response = folks.quinn.post(
        f"{API}/boards/{board}/columns", json={"name": "Finished", "is_done": True}
    )
    assert response.status_code == 409
    assert response.json()["type"].endswith("/done-column-exists")
    assert column_names(folks.quinn, board) == [("To do", 0), ("Doing", 1), ("Done", 2)]
    # once the done column is gone, another can be made
    columns = folks.quinn.get(f"{API}/boards/{board}").json()["columns"]
    assert folks.quinn.delete(f"{API}/boards/{board}/columns/{columns[2]['id']}").status_code == 204
    again = folks.quinn.post(
        f"{API}/boards/{board}/columns", json={"name": "Finished", "is_done": True}
    )
    assert again.status_code == 201
    assert again.json()["is_done"] is True
    assert again.json()["position"] == 2


def test_column_names_are_checked(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    for body in ({"name": ""}, {"name": "x" * 101}, {}):
        assert folks.quinn.post(f"{API}/boards/{board}/columns", json=body).status_code == 422


def test_a_column_is_renamed_and_moved(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    columns = folks.quinn.get(f"{API}/boards/{board}").json()["columns"]
    todo, doing, done = (c["id"] for c in columns)
    url = f"{API}/boards/{board}/columns"
    response = folks.pat.patch(f"{url}/{todo}", json={"name": "Later"})
    assert response.status_code == 200
    assert response.json()["name"] == "Later"
    assert response.json()["position"] == 0  # a rename leaves it where it was
    assert folks.quinn.patch(f"{url}/{todo}", json={"position": 2}).json()["position"] == 2
    assert column_names(folks.quinn, board) == [("Doing", 0), ("Done", 1), ("Later", 2)]
    assert (
        folks.quinn.patch(f"{url}/{todo}", json={"position": 0, "name": "Soon"}).json()["name"]
        == "Soon"
    )
    assert column_names(folks.quinn, board) == [("Soon", 0), ("Doing", 1), ("Done", 2)]
    # too far either way is the nearest end
    assert folks.quinn.patch(f"{url}/{todo}", json={"position": 99}).json()["position"] == 2
    assert folks.quinn.patch(f"{url}/{done}", json={"position": -5}).json()["position"] == 0
    assert column_names(folks.quinn, board) == [("Done", 0), ("Doing", 1), ("Soon", 2)]
    assert folks.quinn.patch(f"{url}/{doing}", json={"position": 1}).json()["position"] == 1
    assert column_names(folks.quinn, board) == [("Done", 0), ("Doing", 1), ("Soon", 2)]


def test_whether_a_column_is_the_done_one_cannot_be_changed(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    columns = folks.quinn.get(f"{API}/boards/{board}").json()["columns"]
    for column in (columns[0], columns[2]):
        response = folks.quinn.patch(
            f"{API}/boards/{board}/columns/{column['id']}", json={"is_done": not column["is_done"]}
        )
        assert response.status_code == 422
    assert [c["is_done"] for c in folks.quinn.get(f"{API}/boards/{board}").json()["columns"]] == [
        False,
        False,
        True,
    ]


def test_a_column_goes_only_when_it_is_empty(folks: Folks, family: Server) -> None:
    board = seed_board(family, folks.ids["quinn"])
    card = seed_card(family, board, column=0)
    columns = folks.quinn.get(f"{API}/boards/{board}").json()["columns"]
    url = f"{API}/boards/{board}/columns"
    refused = folks.quinn.delete(f"{url}/{columns[0]['id']}")
    assert refused.status_code == 409
    assert refused.json()["type"].endswith("/column-not-empty")
    assert len(column_names(folks.quinn, board)) == 3
    # empty ones go, and the rest close up
    assert folks.pat.delete(f"{url}/{columns[1]['id']}").status_code == 204
    assert column_names(folks.quinn, board) == [("To do", 0), ("Done", 1)]
    assert folks.quinn.delete(f"{url}/{columns[1]['id']}").status_code == 404  # already gone
    with Session(family.app.state.engine) as db:
        assert db.get(Card, card) is not None


def test_a_column_of_another_board_is_not_found_through_this_one(folks: Folks) -> None:
    mine = make(folks.quinn, "Mine")
    other = make(folks.quinn, "Other")
    foreign = other["columns"][0]["id"]  # type: ignore[index]
    url = f"{API}/boards/{mine['id']}/columns/{foreign}"
    assert folks.quinn.patch(url, json={"name": "Hijack"}).status_code == 404
    assert folks.quinn.delete(url).status_code == 404
    assert column_names(folks.quinn, other["id"])[0] == ("To do", 0)
    assert (
        folks.quinn.patch(f"{API}/boards/{mine['id']}/columns/{MADE_UP}", json={}).status_code
        == 404
    )


# ---- access on every endpoint -------------------------------------------------------------

ROUTES = [
    ("get", "/boards/{b}", None),
    ("patch", "/boards/{b}", {"name": "New"}),
    ("put", "/boards/{b}/hidden", {"hidden": True}),
    ("put", "/boards/{b}/view", {"view": "cards"}),
    ("post", "/boards/{b}/columns", {"name": "More"}),
    ("patch", "/boards/{b}/columns/{c}", {"name": "New"}),
    ("delete", "/boards/{b}/columns/{c}", None),
]


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_no_endpoint_gives_away_a_board_the_caller_cannot_see(
    folks: Folks, family: Server, method: str, path: str, body: dict[str, object] | None
) -> None:
    ids = folks.ids
    private = seed_board(family, ids["quinn"], visibility="private")
    shared = seed_board(family, ids["quinn"], visibility="shared", shared_with=(ids["pat"],))
    column = folks.quinn.get(f"{API}/boards/{private}").json()["columns"][0]["id"]
    shared_column = folks.quinn.get(f"{API}/boards/{shared}").json()["columns"][0]["id"]

    def call(client: TestClient, board: str, column_id: str) -> tuple[int, dict[str, object]]:
        response = client.request(
            method.upper(), API + path.format(b=board, c=column_id), json=body
        )
        return response.status_code, response.json() if response.content else {}

    for client, board, column_id in (
        (folks.robin, private, column),  # an adult, not the owner
        (folks.pat, private, column),
        (folks.sam, shared, shared_column),
        (folks.robin, shared, shared_column),
    ):
        status, answer = call(client, board, column_id)
        assert status == 404
        assert (status, answer) == call(client, MADE_UP, column_id)
    # and nothing changed
    assert folks.quinn.get(f"{API}/boards/{private}").json()["name"] == "Groceries"
    assert len(folks.quinn.get(f"{API}/boards/{shared}").json()["columns"]) == 3
    with Session(family.app.state.engine) as db:
        assert db.scalars(select(BoardPref)).all() == []


def test_there_is_no_endpoint_that_deletes_a_board(folks: Folks) -> None:
    board = make(folks.quinn)["id"]
    assert folks.quinn.delete(f"{API}/boards/{board}").status_code == 405
    assert folks.quinn.get(f"{API}/boards/{board}").status_code == 200


def test_every_board_route_needs_a_sign_in(folks: Folks, family: Server) -> None:
    board = make(folks.quinn)
    stranger = new_client(family)
    column = board["columns"][0]["id"]  # type: ignore[index]
    for method, path, body in [
        *ROUTES,
        ("get", "/boards", None),
        ("post", "/boards", {"name": "A"}),
    ]:
        response = stranger.request(
            method.upper(), API + path.format(b=board["id"], c=column), json=body
        )
        assert response.status_code == 401, (method, path)


def test_with_the_switch_off_every_board_route_answers_not_found(make_server) -> None:  # type: ignore[no-untyped-def]
    server = make_server()  # nothing switched on
    server.client.post(
        f"{API}/setup",
        json={
            "code": server.code,
            "household_name": "The Test House",
            "name": "Robin",
            "password": "correct horse battery",
        },
    )
    for method, path, body in [
        *ROUTES,
        ("get", "/boards", None),
        ("post", "/boards", {"name": "A"}),
    ]:
        response = server.client.request(
            method.upper(), API + path.format(b=MADE_UP, c=MADE_UP), json=body
        )
        assert response.status_code == 404, (method, path)
        assert response.json()["type"].endswith("/feature-off"), (method, path)


# ---- live events --------------------------------------------------------------------------


@contextmanager
def streams(
    server: Server, **clients: TestClient
) -> Iterator[dict[str, Iterator[tuple[str, dict[str, object]]]]]:
    with ExitStack() as stack:
        base = stack.enter_context(running(server))
        opened = {name: stack.enter_context(listening(base, c)) for name, c in clients.items()}
        for stream in opened.values():
            assert next(stream)[0] == "ready"
        yield opened


marker = count()


def heard(
    server: Server, stream: Iterator[tuple[str, dict[str, object]]]
) -> list[tuple[str, dict[str, object]]]:
    """What has reached this stream so far: everything up to a marker sent to all. Markers sent
    for other streams are stepped over."""
    mine = next(marker)
    server.app.state.bus.publish("test.end", {"n": mine}, audience=EVERYONE)
    out: list[tuple[str, dict[str, object]]] = []
    for name, data in stream:
        if name == "test.end":
            if data["n"] == mine:
                return out
            continue
        out.append((name, data))
    raise AssertionError("the stream closed")


def test_the_right_people_hear_of_a_new_board_and_of_changes_to_it(
    folks: Folks, family: Server
) -> None:
    ids = folks.ids
    with streams(
        family, robin=folks.robin, quinn=folks.quinn, pat=folks.pat, sam=folks.sam
    ) as heard_by:

        def all_heard() -> dict[str, list[tuple[str, dict[str, object]]]]:
            return {name: heard(family, stream) for name, stream in heard_by.items()}

        board = make(folks.quinn, "Trip", visibility="shared", shared_with=[ids["pat"], ids["sam"]])
        board_id = board["id"]
        said = all_heard()
        assert (
            said["quinn"]
            == said["pat"]
            == said["sam"]
            == [("board.created", {"board_id": board_id})]
        )
        assert said["robin"] == []  # cannot see it: told nothing

        folks.pat.post(f"{API}/boards/{board_id}/columns", json={"name": "Packed"})
        column = folks.quinn.get(f"{API}/boards/{board_id}").json()["columns"][-1]["id"]
        said = all_heard()
        assert said["robin"] == []
        assert [n for n, _ in said["quinn"]] == ["column.created"]
        assert said["quinn"][0][1] == {"board_id": board_id, "column_id": column}
        assert said["sam"] == said["pat"] == said["quinn"]

        folks.sam.patch(f"{API}/boards/{board_id}/columns/{column}", json={"name": "Bagged"})
        folks.pat.delete(f"{API}/boards/{board_id}/columns/{column}")
        said = all_heard()
        assert said["robin"] == []
        assert [n for n, _ in said["quinn"]] == ["column.updated", "column.deleted"]
        assert said["pat"] == said["sam"] == said["quinn"]


def test_those_who_lose_a_board_hear_removed_and_the_rest_hear_updated(
    folks: Folks, family: Server
) -> None:
    ids = folks.ids
    board = make(folks.quinn, "Trip", visibility="shared", shared_with=[ids["pat"], ids["sam"]])[
        "id"
    ]
    with streams(
        family, robin=folks.robin, quinn=folks.quinn, pat=folks.pat, sam=folks.sam
    ) as heard_by:

        def all_heard() -> dict[str, list[tuple[str, dict[str, object]]]]:
            return {name: heard(family, stream) for name, stream in heard_by.items()}

        # Pat is taken off; Robin is added at the same time
        folks.quinn.patch(f"{API}/boards/{board}", json={"shared_with": [ids["sam"], ids["robin"]]})
        said = all_heard()
        event = {"board_id": board}
        assert said["pat"] == [("board.removed", event)]
        assert said["quinn"] == said["sam"] == said["robin"] == [("board.updated", event)]

        # shared -> household: nobody loses it, everyone is told it changed
        folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "household"})
        said = all_heard()
        assert all(said[name] == [("board.updated", event)] for name in said)

        # household -> private: all but the owner lose it
        folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "private"})
        said = all_heard()
        assert said["quinn"] == [("board.updated", event)]
        assert said["pat"] == said["sam"] == said["robin"] == [("board.removed", event)]


def test_a_rename_is_heard_by_those_who_see_the_board_and_not_by_others(
    folks: Folks, family: Server
) -> None:
    board = make(folks.quinn, visibility="private")["id"]
    with streams(family, quinn=folks.quinn, robin=folks.robin) as heard_by:
        folks.quinn.patch(f"{API}/boards/{board}", json={"name": "Secret plans"})
        assert heard(family, heard_by["quinn"]) == [("board.updated", {"board_id": board})]
        assert heard(family, heard_by["robin"]) == []


def test_hide_and_view_are_told_only_to_the_one_who_chose(folks: Folks, family: Server) -> None:
    board = make(folks.quinn)["id"]
    with streams(family, pat=folks.pat, quinn=folks.quinn) as heard_by:
        folks.pat.put(f"{API}/boards/{board}/hidden", json={"hidden": True})
        folks.pat.put(f"{API}/boards/{board}/view", json={"view": "checklist"})
        event = ("board.pref", {"board_id": board})
        assert heard(family, heard_by["pat"]) == [event, event]
        assert heard(family, heard_by["quinn"]) == []


def test_a_refused_change_is_told_to_no_one(folks: Folks, family: Server) -> None:
    board = make(folks.quinn)["id"]
    with streams(family, quinn=folks.quinn, pat=folks.pat) as heard_by:
        assert folks.pat.patch(f"{API}/boards/{board}", json={"name": "Mine"}).status_code == 403
        assert (
            folks.quinn.patch(f"{API}/boards/{board}", json={"visibility": "shared"}).status_code
            == 422
        )
        assert (
            folks.quinn.post(
                f"{API}/boards/{board}/columns", json={"name": "X", "is_done": True}
            ).status_code
            == 409
        )
        assert heard(family, heard_by["quinn"]) == []
        assert heard(family, heard_by["pat"]) == []
