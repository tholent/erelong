"""ADR-024: each member has a colour everyone sees and a look only they see."""

from collections.abc import Callable
from typing import get_args

import pytest

from erelong import models
from erelong.api import schemas
from erelong.people import colour_for_next
from tests.conftest import Server, add_member, join, sign_up

ORDER = ["teal", "blue", "plum", "clay", "gold", "olive", "rose", "stone"]
LOOK = {"look": "plain", "accent": "plum", "mode": "dark"}
DEFAULT = {"look": "paper", "accent": "green", "mode": "auto"}


def test_the_allowed_values_are_the_ones_the_contract_names() -> None:
    assert list(models.COLOURS) == ORDER
    assert list(get_args(schemas.Colour)) == ORDER
    assert list(get_args(schemas.Look)) == ["paper", "stone", "plain"] == list(models.LOOKS)
    assert list(get_args(schemas.Accent)) == ["green", "blue", "plum", "graphite"]
    assert list(models.ACCENTS) == list(get_args(schemas.Accent))
    assert list(get_args(schemas.Mode)) == ["light", "dark", "auto"] == list(models.MODES)


def test_the_first_free_colour_is_given_in_order() -> None:
    assert colour_for_next([]) == "teal"
    assert colour_for_next(["teal"]) == "blue"
    assert colour_for_next(["teal", "blue", "clay"]) == "plum"
    # A gap left by a colour someone changed away from is filled first.
    assert colour_for_next(["blue", "plum"]) == "teal"
    assert colour_for_next(ORDER[:7]) == "stone"


def test_when_all_eight_are_taken_the_least_used_is_given_and_ties_go_to_the_earliest() -> None:
    assert colour_for_next(ORDER) == "teal"
    assert colour_for_next([*ORDER, "teal"]) == "blue"
    assert colour_for_next([*ORDER, "teal", "blue", "plum"]) == "clay"
    assert colour_for_next(ORDER * 2) == "teal"
    # Not tied: stone is the only colour used once.
    assert colour_for_next([*ORDER[:7] * 2, "stone"]) == "stone"


def test_setup_gives_the_first_adult_the_first_colour_and_the_default_look(
    household: Server,
) -> None:
    me = household.client.get("/api/v1/auth/me").json()
    assert me["member"]["color"] == "teal"
    assert me["appearance"] == DEFAULT


def test_setup_itself_answers_with_both(server: Server) -> None:
    body = server.client.post(
        "/api/v1/setup",
        json={
            "code": server.code,
            "household_name": "H",
            "name": "Robin",
            "password": "long enough pw",
        },
    ).json()
    assert body["member"]["color"] == "teal"
    assert body["appearance"] == DEFAULT


def test_members_are_given_the_colours_in_order_and_join_keeps_it(household: Server) -> None:
    colours = []
    for name in ["Ana", "Bo", "Cy"]:
        member, code = add_member(household, name)
        colours.append(member["color"])
        signed_in = join(household, code).get("/api/v1/auth/me").json()
        assert signed_in["member"]["color"] == member["color"]
        assert signed_in["appearance"] == DEFAULT
    assert colours == ["blue", "plum", "clay"]
    listed = [m["color"] for m in household.client.get("/api/v1/members").json()]
    assert listed == ["teal", "blue", "plum", "clay"]


def test_the_ninth_member_is_given_the_least_used_colour(household: Server) -> None:
    colours = [add_member(household, f"Person {n}")[0]["color"] for n in range(8)]
    assert colours == [*ORDER[1:], "teal"]  # Robin has teal; the eighth person repeats it
    assert add_member(household, "Person 9")[0]["color"] == "blue"


def test_a_colour_a_person_left_is_given_to_the_next_one(household: Server) -> None:
    ana, _ = sign_up(household, "Ana")  # blue
    add_member(household, "Bo")  # plum
    household.client.delete(f"/api/v1/members/{ana}")
    assert add_member(household, "Cy")[0]["color"] == "blue"


def test_a_person_changes_their_own_colour_and_everyone_sees_it(family: Server) -> None:
    ana_id, ana = sign_up(family, "Ana")
    response = ana.put("/api/v1/auth/me/color", json={"color": "rose"})
    assert response.status_code == 200
    assert response.json()["id"] == ana_id
    assert response.json()["color"] == "rose"
    assert "appearance" not in response.json()
    seen = {m["name"]: m["color"] for m in family.client.get("/api/v1/members").json()}
    assert seen == {"Robin": "teal", "Ana": "rose"}
    assert ana.get("/api/v1/auth/me").json()["member"]["color"] == "rose"


def test_two_people_may_choose_the_same_colour(family: Server) -> None:
    _, ana = sign_up(family, "Ana")
    assert ana.put("/api/v1/auth/me/color", json={"color": "teal"}).status_code == 200
    assert family.client.put("/api/v1/auth/me/color", json={"color": "teal"}).status_code == 200
    assert [m["color"] for m in family.client.get("/api/v1/members").json()] == ["teal", "teal"]


def test_a_colour_change_touches_only_the_one_person(family: Server) -> None:
    sign_up(family, "Ana")
    family.client.put("/api/v1/auth/me/color", json={"color": "stone"})
    assert [m["color"] for m in family.client.get("/api/v1/members").json()] == ["stone", "blue"]


def test_a_person_saves_their_own_look_and_it_comes_back(family: Server) -> None:
    response = family.client.put("/api/v1/auth/me/appearance", json=LOOK)
    assert response.status_code == 200
    assert response.json() == LOOK
    assert family.client.get("/api/v1/auth/me").json()["appearance"] == LOOK


def test_the_look_is_kept_across_a_new_sign_in(family: Server) -> None:
    family.client.put("/api/v1/auth/me/appearance", json=LOOK)
    again = family.client.post(
        "/api/v1/auth/login", json={"name": "Robin", "password": "correct horse battery"}
    )
    assert again.json()["appearance"] == LOOK


def test_nobody_can_read_or_set_another_persons_look(family: Server) -> None:
    ana_id, ana = sign_up(family, "Ana")
    ana.put("/api/v1/auth/me/appearance", json=LOOK)
    # Not in the list of members, to the adult or to anyone, nor in any member record they get back.
    for listing in (family.client.get("/api/v1/members"), ana.get("/api/v1/members")):
        for row in listing.json():
            assert not {"appearance", "look", "accent", "mode"} & set(row)
    # The adult's own look is untouched by Ana's, and Ana's is not in the adult's /auth/me.
    assert family.client.get("/api/v1/auth/me").json()["appearance"] == DEFAULT
    assert family.client.get(f"/api/v1/members/{ana_id}").status_code in (404, 405)
    # The only write is on yourself: there is no way to name someone else.
    family.client.put(
        "/api/v1/auth/me/appearance", json={"look": "stone", "accent": "blue", "mode": "light"}
    )
    assert ana.get("/api/v1/auth/me").json()["appearance"] == LOOK
    # Other member records an adult gets back carry no look either.
    promoted = family.client.patch(f"/api/v1/members/{ana_id}", json={"role": "adult"}).json()
    assert not {"appearance", "look", "accent", "mode"} & set(promoted)
    added, _ = add_member(family, "Bo")
    assert not {"appearance", "look", "accent", "mode"} & set(added)


@pytest.mark.parametrize(
    "body",
    [
        {"look": "neon", "accent": "green", "mode": "auto"},
        {"look": "paper", "accent": "red", "mode": "auto"},
        {"look": "paper", "accent": "green", "mode": "night"},
        {"look": "paper", "accent": "green"},
        {},
        {"look": None, "accent": "green", "mode": "auto"},
    ],
)
def test_a_look_that_is_not_one_of_the_choices_is_refused(
    family: Server, body: dict[str, object]
) -> None:
    response = family.client.put("/api/v1/auth/me/appearance", json=body)
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    assert family.client.get("/api/v1/auth/me").json()["appearance"] == DEFAULT


@pytest.mark.parametrize(
    "body", [{"color": "purple"}, {"color": ""}, {}, {"color": None}, {"color": "TEAL"}]
)
def test_a_colour_that_is_not_one_of_the_eight_is_refused(
    family: Server, body: dict[str, object]
) -> None:
    response = family.client.put("/api/v1/auth/me/color", json=body)
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    assert family.client.get("/api/v1/auth/me").json()["member"]["color"] == "teal"


def test_both_need_a_signed_in_member(family: Server) -> None:
    from tests.conftest import new_client

    stranger = new_client(family)
    assert stranger.put("/api/v1/auth/me/appearance", json=LOOK).status_code == 401
    assert stranger.put("/api/v1/auth/me/color", json={"color": "blue"}).status_code == 401


def test_the_database_itself_refuses_a_value_that_is_not_allowed(household: Server) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    for column in ("color", "look", "accent", "mode"):
        with household.app.state.engine.begin() as connection, pytest.raises(IntegrityError):
            connection.execute(text(f"UPDATE member SET {column} = 'nope'"))  # noqa: S608


def test_with_the_switch_off_both_are_refused_but_colours_are_still_given(
    make_server: Callable[..., Server],
) -> None:
    off = make_server(features="boards")
    off.client.post(
        "/api/v1/setup",
        json={
            "code": off.code,
            "household_name": "H",
            "name": "Robin",
            "password": "long enough pw",
        },
    )
    assert off.client.get("/api/v1/features").json()["features"]["appearance"] is False
    for url, body in (
        ("/api/v1/auth/me/appearance", LOOK),
        ("/api/v1/auth/me/color", {"color": "blue"}),
    ):
        response = off.client.put(url, json=body)
        assert response.status_code == 404
        assert response.json()["type"].endswith("/feature-off")
    # Colour assignment is data, so it happens, and the look is still reported (as the default).
    assert add_member(off, "Ana")[0]["color"] == "blue"
    me = off.client.get("/api/v1/auth/me").json()
    assert me["member"]["color"] == "teal" and me["appearance"] == DEFAULT


def test_the_switch_needs_nothing_else_and_the_two_are_answered_when_it_is_on(
    make_server: Callable[..., Server],
) -> None:
    on = make_server(features="appearance")
    on.client.post(
        "/api/v1/setup",
        json={
            "code": on.code,
            "household_name": "H",
            "name": "Robin",
            "password": "long enough pw",
        },
    )
    assert on.client.put("/api/v1/auth/me/appearance", json=LOOK).json() == LOOK
    assert (
        on.client.put("/api/v1/auth/me/color", json={"color": "olive"}).json()["color"] == "olive"
    )
