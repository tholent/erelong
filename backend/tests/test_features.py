"""ADR-014: a switched-off feature is refused by its endpoints and reported off to the web app."""

import pytest
from fastapi import Depends

from erelong.app import create_app
from erelong.config import Settings
from erelong.features import Features, MissingFeatureError, UnknownFeatureError, require_feature
from tests.conftest import Server


def test_every_m1_switch_starts_off(household: Server) -> None:
    assert household.client.get("/api/v1/features").json() == {
        "features": {
            "appearance": False,
            "boards": False,
            "cards": False,
            "install": False,
            "offline": False,
            "password-reset": False,
            "pictures": False,
            "sharing": False,
            "today": False,
            "trips": False,
            "views": False,
        }
    }


def test_a_switch_cannot_be_on_without_the_ones_it_needs(tmp_path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(MissingFeatureError, match="cards needs boards"):
        create_app(Settings(data_dir=tmp_path, features="cards"))
    with pytest.raises(MissingFeatureError, match="today needs cards"):
        create_app(Settings(data_dir=tmp_path, features="boards,today"))
    with pytest.raises(MissingFeatureError, match="trips needs cards"):
        create_app(Settings(data_dir=tmp_path, features="boards,trips"))
    with pytest.raises(MissingFeatureError, match="offline needs cards"):
        create_app(Settings(data_dir=tmp_path, features="boards,offline"))
    with pytest.raises(MissingFeatureError, match="views needs cards"):
        create_app(Settings(data_dir=tmp_path, features="boards,views"))
    with pytest.raises(MissingFeatureError, match="sharing needs boards"):
        create_app(Settings(data_dir=tmp_path, features="sharing"))
    create_app(Settings(data_dir=tmp_path, features="pictures")).state.engine.dispose()
    create_app(Settings(data_dir=tmp_path, features="boards,cards,today")).state.engine.dispose()
    create_app(Settings(data_dir=tmp_path, features="install")).state.engine.dispose()


def test_the_login_page_and_setup_are_not_behind_a_switch(server: Server) -> None:
    assert server.client.get("/api/v1/features").status_code == 200  # open to a signed-out browser
    assert server.client.get("/api/v1/setup/status").status_code == 200


def test_a_switched_off_feature_is_reported_off_and_refused(make_server) -> None:  # type: ignore[no-untyped-def]
    server = make_server(extra_features={"gift-lists": "gift lists"})

    def gift_lists() -> list[str]:
        return []

    server.app.get("/api/v1/gift-lists", dependencies=[Depends(require_feature("gift-lists"))])(
        gift_lists
    )

    assert server.client.get("/api/v1/features").json()["features"]["gift-lists"] is False
    response = server.client.get("/api/v1/gift-lists")
    assert response.status_code == 404
    assert response.json()["type"].endswith("/feature-off")


def test_a_switched_on_feature_is_reported_on_and_answers(make_server) -> None:  # type: ignore[no-untyped-def]
    server = make_server(extra_features={"gift-lists": "gift lists"}, features="gift-lists")

    def gift_lists() -> list[str]:
        return ["a"]

    server.app.get("/api/v1/gift-lists", dependencies=[Depends(require_feature("gift-lists"))])(
        gift_lists
    )

    assert server.client.get("/api/v1/features").json()["features"]["gift-lists"] is True
    assert server.client.get("/api/v1/gift-lists").json() == ["a"]


def test_a_misspelt_switch_stops_the_server_from_starting(tmp_path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(UnknownFeatureError, match="giftlists"):
        create_app(Settings(data_dir=tmp_path, features="giftlists"))


def test_asking_about_a_switch_that_does_not_exist_is_an_error_not_off() -> None:
    with pytest.raises(UnknownFeatureError):
        Features({}, []).is_on("nope")
