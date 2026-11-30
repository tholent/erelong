"""Login, logout, sessions and passwords."""

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from erelong.models import AuthSession, Member
from erelong.security import token_hash
from erelong.timeutil import utcnow
from tests.conftest import PASSWORD, Server, add_member, join, new_client


def login(server: Server, name: str, password: str):  # type: ignore[no-untyped-def]
    client = new_client(server)
    return client, client.post("/api/v1/auth/login", json={"name": name, "password": password})


def test_login_signs_in_and_logout_signs_out(household: Server) -> None:
    client, response = login(household, "robin", PASSWORD)  # names ignore case
    assert response.status_code == 200
    assert response.json()["member"]["name"] == "Robin"
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_logout_ends_the_login_on_the_server_not_only_in_the_browser(household: Server) -> None:
    client, _ = login(household, "Robin", PASSWORD)
    token = client.cookies["erelong_session"]
    client.post("/api/v1/auth/logout")
    client.cookies.set("erelong_session", token)  # someone kept a copy of the cookie
    assert client.get("/api/v1/auth/me").status_code == 401


def test_a_wrong_password_and_an_unknown_name_look_exactly_alike(household: Server) -> None:
    _, wrong = login(household, "Robin", "not the password")
    _, unknown = login(household, "Nobody", PASSWORD)
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.headers.get("set-cookie") is None


def test_someone_who_has_not_joined_cannot_log_in(household: Server) -> None:
    add_member(household, "Quinn")
    _, response = login(household, "Quinn", "")
    assert response.status_code == 422  # empty is not even a try
    _, response = login(household, "Quinn", PASSWORD)
    assert response.status_code == 401


def test_the_cookie_is_http_only_and_same_site(household: Server) -> None:
    _, response = login(household, "Robin", PASSWORD)
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "secure" not in cookie  # plain http in the test, and the setting is "auto"


def test_the_cookie_is_secure_over_https_and_when_forced(make_server) -> None:  # type: ignore[no-untyped-def]
    forced = make_server(cookie_secure="true")
    forced.client.post(
        "/api/v1/setup",
        json={
            "code": forced.code,
            "household_name": "H",
            "name": "Robin",
            "password": PASSWORD,
        },
    )
    response = forced.client.post(
        "/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD}
    )
    assert "secure" in response.headers["set-cookie"].lower()


def test_ten_wrong_passwords_for_a_name_make_it_wait_even_with_the_right_one(
    household: Server,
) -> None:
    client = new_client(household)
    for _ in range(10):
        client.post("/api/v1/auth/login", json={"name": "Robin", "password": "nope nope nope"})
    response = client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert response.json()["type"].endswith("/too-many-tries")


def test_unknown_names_are_throttled_too(household: Server) -> None:
    client = new_client(household)
    for _ in range(10):
        client.post("/api/v1/auth/login", json={"name": "Ghost", "password": "nope nope nope"})
    response = client.post("/api/v1/auth/login", json={"name": "Ghost", "password": "x"})
    assert response.status_code == 429  # so the wait does not tell a real name from a made-up one


def test_a_good_login_clears_that_names_count(household: Server) -> None:
    client = new_client(household)
    for _ in range(9):
        client.post("/api/v1/auth/login", json={"name": "Robin", "password": "nope nope nope"})
    assert (
        client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD}).status_code
        == 200
    )
    for _ in range(9):
        client.post("/api/v1/auth/login", json={"name": "Robin", "password": "nope nope nope"})
    assert (
        client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD}).status_code
        == 200
    )


def test_an_expired_login_is_refused_and_removed(household: Server) -> None:
    client, _ = login(household, "Robin", PASSWORD)
    token = token_hash(client.cookies["erelong_session"])
    with Session(household.app.state.engine) as db:
        db.execute(update(AuthSession).values(expires_at=utcnow() - timedelta(seconds=1)))
        db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401
    with Session(household.app.state.engine) as db:
        assert token not in [row.token_hash for row in db.scalars(select(AuthSession))]


def test_nothing_secret_is_stored_in_the_clear(household: Server) -> None:
    client, _ = login(household, "Robin", PASSWORD)
    token = client.cookies["erelong_session"]
    with Session(household.app.state.engine) as db:
        member = db.scalars(select(Member)).one()
        assert member.password_hash is not None
        assert member.password_hash.startswith("$argon2id$")
        assert PASSWORD not in member.password_hash
        assert token not in [row.token_hash for row in db.scalars(select(AuthSession))]


def test_changing_the_password_ends_every_other_login(household: Server) -> None:
    mine, _ = login(household, "Robin", PASSWORD)
    other, _ = login(household, "Robin", PASSWORD)
    new = "a different long password"
    wrong = mine.post(
        "/api/v1/auth/password", json={"current_password": "nope nope nope", "new_password": new}
    )
    assert wrong.status_code == 403
    done = mine.post(
        "/api/v1/auth/password", json={"current_password": PASSWORD, "new_password": new}
    )
    assert done.status_code == 204
    assert mine.get("/api/v1/auth/me").status_code == 200
    assert other.get("/api/v1/auth/me").status_code == 401
    assert login(household, "Robin", PASSWORD)[1].status_code == 401
    assert login(household, "Robin", new)[1].status_code == 200


def test_routes_that_need_a_login_refuse_strangers(household: Server) -> None:
    stranger = new_client(household)
    for method, path in [
        ("get", "/api/v1/auth/me"),
        ("get", "/api/v1/household"),
        ("get", "/api/v1/members"),
        ("get", "/api/v1/events/stream"),
        ("post", "/api/v1/members"),
        ("post", "/api/v1/auth/password"),
    ]:
        response = getattr(stranger, method)(path)
        assert response.status_code in (401, 422), (path, response.status_code)
        if response.status_code == 422:  # the body is checked before the login on some routes
            response = getattr(stranger, method)(path, json={})
    assert stranger.get("/api/v1/members").status_code == 401


def test_a_plain_member_can_see_the_household_but_not_run_it(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    quinn = join(household, code)
    assert quinn.get("/api/v1/household").json()["name"] == "The Test House"
    assert [m["name"] for m in quinn.get("/api/v1/members").json()] == ["Robin", "Quinn"]
    assert quinn.post("/api/v1/members", json={"name": "Sam"}).status_code == 403
