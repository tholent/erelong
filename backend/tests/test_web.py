"""The files a phone needs to install erelong (manifest, worker) are served as themselves."""

from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import Server

SHELL = "<!doctype html><title>erelong</title>"


def _web(tmp_path: Path) -> Path:
    web = tmp_path / "web"
    (web / "icons").mkdir(parents=True)
    (web / "index.html").write_text(SHELL)
    (web / "manifest.webmanifest").write_text('{"name": "erelong"}')
    (web / "service-worker.js").write_text("self.addEventListener('fetch', () => {})")
    (web / "icons" / "icon-192.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return web


def test_the_manifest_and_the_service_worker_are_served_as_themselves(
    make_server: Callable[..., Server], tmp_path: Path
) -> None:
    client: TestClient = make_server(web_dir=_web(tmp_path)).client

    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert manifest.headers["content-type"].split(";")[0] == "application/manifest+json"
    assert manifest.json() == {"name": "erelong"}
    assert manifest.headers["cache-control"] == "no-cache"

    worker = client.get("/service-worker.js")
    assert worker.status_code == 200
    assert worker.headers["content-type"].split(";")[0] in {
        "text/javascript",
        "application/javascript",
    }
    assert worker.headers["cache-control"] == "no-cache"
    assert "addEventListener" in worker.text
    assert SHELL not in worker.text

    icon = client.get("/icons/icon-192.png")
    assert icon.status_code == 200
    assert icon.headers["content-type"] == "image/png"


def test_a_missing_worker_is_never_sent_as_javascript(
    make_server: Callable[..., Server], tmp_path: Path
) -> None:
    # With no worker built, the app page comes back as a page, so no browser runs it as a script.
    web = _web(tmp_path)
    (web / "service-worker.js").unlink()
    client: TestClient = make_server(web_dir=web).client
    response = client.get("/service-worker.js")
    assert response.headers["content-type"].startswith("text/html")
    assert response.text == SHELL
