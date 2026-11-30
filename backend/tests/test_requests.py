"""Headers, other-site protection, health and the web app's fallback."""

from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from erelong import __version__
from tests.conftest import PASSWORD, Server, new_client

LOGIN = {"name": "Robin", "password": PASSWORD}


def test_health_reports_the_version_and_the_commit(make_server: Callable[..., Server]) -> None:
    server = make_server(git_commit="abc1234")
    body = server.client.get("/healthz").json()
    assert body == {"status": "ok", "version": __version__, "commit": "abc1234"}


def test_responses_carry_the_safety_headers(household: Server) -> None:
    response = household.client.get("/api/v1/auth/me")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "same-origin"
    assert response.headers["cache-control"] == "no-store"


def test_errors_are_problem_json(server: Server) -> None:
    response = server.client.get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 404


def test_a_change_asked_for_by_another_site_is_refused(household: Server) -> None:
    client = new_client(household)
    hostile = {"Origin": "https://evil.example"}
    assert client.post("/api/v1/auth/login", json=LOGIN, headers=hostile).status_code == 403
    cross = {"Sec-Fetch-Site": "cross-site"}
    assert client.post("/api/v1/auth/login", json=LOGIN, headers=cross).status_code == 403
    same_site = {"Sec-Fetch-Site": "same-site"}
    assert client.post("/api/v1/auth/login", json=LOGIN, headers=same_site).status_code == 403


def test_the_apps_own_pages_and_plain_scripts_are_let_through(household: Server) -> None:
    client = new_client(household)
    own = {"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"}
    assert client.post("/api/v1/auth/login", json=LOGIN, headers=own).status_code == 200
    assert new_client(household).post("/api/v1/auth/login", json=LOGIN).status_code == 200


def test_a_proxy_that_changes_the_host_is_let_through_by_its_forwarded_host(
    household: Server,
) -> None:
    client = new_client(household)
    headers = {"Origin": "https://erelong.home.example", "X-Forwarded-Host": "erelong.home.example"}
    assert client.post("/api/v1/auth/login", json=LOGIN, headers=headers).status_code == 200


def test_a_trusted_origin_can_be_named_in_the_settings(make_server: Callable[..., Server]) -> None:
    server = make_server(trusted_origins="https://erelong.home.example")
    headers = {"Origin": "https://erelong.home.example"}
    response = server.client.post("/api/v1/auth/login", json=LOGIN, headers=headers)
    assert response.status_code == 401  # allowed through; there is just no such household yet


def test_reading_is_never_blocked_by_the_origin_check(household: Server) -> None:
    response = household.client.get("/api/v1/auth/me", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200


def test_the_web_app_is_served_with_a_fallback_for_its_own_paths(
    make_server: Callable[..., Server], tmp_path: Path
) -> None:
    web = tmp_path / "web"
    (web / "_app" / "immutable").mkdir(parents=True)
    (web / "index.html").write_text("<!doctype html><title>erelong</title>")
    (web / "_app" / "immutable" / "app.abc123.js").write_text("console.log(1)")
    client: TestClient = make_server(web_dir=web).client
    for path in ("/", "/login", "/setup", "/some/deep/page"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert "<title>erelong</title>" in response.text
        assert response.headers["cache-control"] == "no-cache"
    asset = client.get("/_app/immutable/app.abc123.js")
    assert asset.status_code == 200
    assert "immutable" in asset.headers["cache-control"]
    assert client.get("/_app/immutable/missing.js").status_code == 404
    missing = client.get("/api/v1/nothing-here")
    assert missing.status_code == 404
    assert missing.headers["content-type"].startswith("application/problem+json")
    assert client.get("/healthz").json()["status"] == "ok"
