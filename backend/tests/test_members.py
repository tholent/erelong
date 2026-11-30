"""Household and members: adding, joining, promoting, removing."""

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from erelong.models import AuthSession, Invite
from erelong.timeutil import utcnow
from tests.conftest import PASSWORD, Server, add_member, join, new_client


def test_an_adult_adds_someone_who_joins_with_a_code_and_picks_their_own_password(
    household: Server,
) -> None:
    member, code = add_member(household, "Quinn")
    assert member["pending"] is True
    quinn = join(household, code, "quinn picks this one")
    me = quinn.get("/api/v1/auth/me").json()
    assert me["member"]["name"] == "Quinn"
    assert me["member"]["role"] == "member"
    assert me["member"]["pending"] is False
    again = new_client(household).post(
        "/api/v1/auth/login", json={"name": "Quinn", "password": "quinn picks this one"}
    )
    assert again.status_code == 200


def test_a_join_code_works_once(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    join(household, code)
    second = new_client(household).post("/api/v1/join", json={"code": code, "password": PASSWORD})
    assert second.status_code == 403
    assert second.json()["type"].endswith("/bad-join-code")


def test_a_join_code_can_be_typed_loosely(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    join(household, code.lower().replace("-", " "))


def test_an_expired_join_code_is_refused(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    with Session(household.app.state.engine) as db:
        db.execute(update(Invite).values(expires_at=utcnow() - timedelta(seconds=1)))
        db.commit()
    response = new_client(household).post("/api/v1/join", json={"code": code, "password": PASSWORD})
    assert response.status_code == 403


def test_guessing_join_codes_is_throttled(household: Server) -> None:
    add_member(household, "Quinn")
    client = new_client(household)
    for _ in range(20):
        client.post("/api/v1/join", json={"code": "AAAA-AAAA-AAAA-AAAA", "password": PASSWORD})
    response = client.post(
        "/api/v1/join", json={"code": "AAAA-AAAA-AAAA-AAAA", "password": PASSWORD}
    )
    assert response.status_code == 429


def test_a_new_join_code_replaces_the_old_one_for_someone_not_yet_joined(
    household: Server,
) -> None:
    member, old = add_member(household, "Quinn")
    fresh = household.client.post(f"/api/v1/members/{member['id']}/join-code").json()["join_code"]
    refused = new_client(household).post("/api/v1/join", json={"code": old, "password": PASSWORD})
    assert refused.status_code == 403
    join(household, fresh)


def test_an_adult_cannot_reset_the_password_of_someone_who_has_joined(household: Server) -> None:
    member, code = add_member(household, "Quinn")
    join(household, code)
    response = household.client.post(f"/api/v1/members/{member['id']}/join-code")
    assert response.status_code == 409  # otherwise an adult could sign in as them
    with Session(household.app.state.engine) as db:
        assert db.scalars(select(Invite)).all() == []


def test_join_codes_are_stored_hashed(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    with Session(household.app.state.engine) as db:
        stored = db.scalars(select(Invite)).one().code_hash
    assert code.replace("-", "") not in stored
    assert len(stored) == 64


def test_names_are_unique_whatever_the_case_or_spacing(household: Server) -> None:
    add_member(household, "Quinn Lee")
    for name in ("quinn lee", "  QUINN   Lee ", "robin"):
        response = household.client.post("/api/v1/members", json={"name": name})
        assert response.status_code == 409, name


def test_an_adult_can_promote_a_member_and_the_new_adult_can_add_people(household: Server) -> None:
    member, code = add_member(household, "Quinn")
    quinn = join(household, code)
    assert quinn.post("/api/v1/members", json={"name": "Sam"}).status_code == 403
    promoted = household.client.patch(f"/api/v1/members/{member['id']}", json={"role": "adult"})
    assert promoted.json()["role"] == "adult"
    assert quinn.post("/api/v1/members", json={"name": "Sam"}).status_code == 201


def test_a_member_cannot_promote_themselves(household: Server) -> None:
    member, code = add_member(household, "Quinn")
    quinn = join(household, code)
    response = quinn.patch(f"/api/v1/members/{member['id']}", json={"role": "adult"})
    assert response.status_code == 403
    assert quinn.get("/api/v1/auth/me").json()["member"]["role"] == "member"


def test_removing_a_member_ends_their_logins_and_frees_their_name(household: Server) -> None:
    member, code = add_member(household, "Quinn")
    quinn = join(household, code)
    assert household.client.delete(f"/api/v1/members/{member['id']}").status_code == 204
    assert quinn.get("/api/v1/auth/me").status_code == 401
    with Session(household.app.state.engine) as db:
        assert (
            db.scalars(select(AuthSession).where(AuthSession.member_id == member["id"])).all() == []
        )
    assert household.client.post("/api/v1/members", json={"name": "Quinn"}).status_code == 201


def test_an_adult_cannot_be_removed_so_the_household_always_has_one(household: Server) -> None:
    me = household.client.get("/api/v1/auth/me").json()["member"]
    response = household.client.delete(f"/api/v1/members/{me['id']}")
    assert response.status_code == 409
    other, _ = add_member(household, "Quinn", role="adult")
    assert household.client.delete(f"/api/v1/members/{other['id']}").status_code == 409


def test_a_member_cannot_remove_anyone(household: Server) -> None:
    me = household.client.get("/api/v1/auth/me").json()["member"]
    _, code = add_member(household, "Quinn")
    quinn = join(household, code)
    assert quinn.delete(f"/api/v1/members/{me['id']}").status_code == 403


def test_the_member_list_never_carries_a_secret(household: Server) -> None:
    _, code = add_member(household, "Quinn")
    text = household.client.get("/api/v1/members").text
    assert "password" not in text
    assert "hash" not in text
    assert code not in text
