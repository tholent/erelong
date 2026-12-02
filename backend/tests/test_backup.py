"""ADR-017: ``erelong backup`` makes a consistent copy of the SQLite database, server running."""

import os
import re
import shutil
import sqlite3
import stat
from collections.abc import Callable
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from erelong import backup
from erelong.app import create_app
from erelong.cli import main
from erelong.config import Settings
from tests.conftest import ORIGIN, PASSWORD, Server, add_member, join

pytestmark = pytest.mark.skipif(
    bool(os.environ.get("ERELONG_TEST_DATABASE_URL")), reason="backup is for the SQLite file"
)

LINE = re.compile(r"backup ok (?P<path>/\S+/erelong-\d{8}-\d{6}\.db) (?P<size>\d+) bytes")


@pytest.fixture(autouse=True)
def own_data_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The command reads its settings from the environment, as it does in the container."""
    monkeypatch.setenv("ERELONG_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ERELONG_DATABASE_URL", raising=False)


@pytest.fixture
def family_data(make_server: Callable[..., Server]) -> Server:
    """A running server whose database holds a household, an adult and a member."""
    server = make_server()
    done = server.client.post(
        "/api/v1/setup",
        json={
            "code": server.code,
            "household_name": "The Test House",
            "name": "Robin",
            "password": PASSWORD,
        },
    )
    assert done.status_code == 201
    _, code = add_member(server, "Quinn")
    join(server, code)
    return server


def rows(path: Path, query: str) -> list[tuple[object, ...]]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(["backup", *args])
    out, err = capsys.readouterr()
    return code, out, err


def test_a_backup_holds_the_same_rows_as_the_live_database(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = run(capsys)
    assert (code, err) == (0, "")
    found = LINE.fullmatch(out.rstrip("\n"))
    assert found, out
    assert out.count("\n") == 1  # exactly one line
    copy = Path(found["path"])
    assert copy.parent == (tmp_path / "backups").resolve()
    assert int(found["size"]) == copy.stat().st_size > 0
    live = tmp_path / "erelong.db"
    for table in ("household", "member", "auth_session", "alembic_version"):
        query = f"SELECT * FROM {table} ORDER BY 1"  # noqa: S608 - fixed names
        assert rows(copy, query) == rows(live, query)
    assert [row[0] for row in rows(copy, "SELECT name FROM member ORDER BY name")] == [
        "Quinn",
        "Robin",
    ]
    assert rows(copy, "PRAGMA integrity_check") == [("ok",)]


def test_the_copy_is_private_and_stands_alone(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = run(capsys)
    copy = Path(str(LINE.fullmatch(out.rstrip("\n"))["path"]))  # type: ignore[index]
    assert stat.S_IMODE(copy.stat().st_mode) == 0o600
    assert stat.S_IMODE(copy.parent.stat().st_mode) == 0o700
    assert rows(copy, "PRAGMA journal_mode") == [
        ("delete",)
    ]  # not WAL: one file, nothing beside it
    assert sorted(path.name for path in copy.parent.iterdir()) == [copy.name]


def test_the_server_keeps_working_and_a_second_backup_is_a_second_file(
    family_data: Server,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Later(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[no-untyped-def]
            return datetime(2031, 5, 6, 7, 8, 9, tzinfo=UTC)

    monkeypatch.setattr(backup, "datetime", Later)
    assert run(capsys)[0] == 0
    assert (tmp_path / "backups" / "erelong-20310506-070809.db").is_file()
    assert family_data.client.get("/api/v1/auth/me").status_code == 200
    # The same second again: the first copy is never written over.
    code, out, err = run(capsys)
    assert (code, out) == (1, "")
    assert "already exists" in err


def test_the_name_is_the_utc_time(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = datetime.now(UTC).replace(microsecond=0)
    _, out, _ = run(capsys)
    after = datetime.now(UTC)
    stamp = Path(str(LINE.fullmatch(out.rstrip("\n"))["path"])).stem.removeprefix("erelong-")  # type: ignore[index]
    taken = datetime.strptime(stamp, "%Y%m%d-%H%M%S").replace(tzinfo=UTC)
    assert before <= taken <= after


def test_a_write_in_progress_is_not_half_in_the_copy(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    live = sqlite3.connect(tmp_path / "erelong.db", isolation_level=None)
    try:
        live.execute("CREATE TABLE probe (note TEXT)")
        live.execute("INSERT INTO probe VALUES ('committed')")
        live.execute("BEGIN IMMEDIATE")  # another writer, mid-transaction
        live.execute("INSERT INTO probe VALUES ('not committed yet')")
        code, out, err = run(capsys)
        live.execute("ROLLBACK")
    finally:
        live.close()
    assert (code, err) == (0, "")
    copy = Path(str(LINE.fullmatch(out.rstrip("\n"))["path"]))  # type: ignore[index]
    assert rows(copy, "SELECT note FROM probe") == [("committed",)]
    assert rows(copy, "PRAGMA integrity_check") == [("ok",)]
    assert len(rows(copy, "SELECT id FROM member")) == 2


def test_a_chosen_folder_is_made_private_when_it_is_new(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "elsewhere" / "copies"
    code, out, _ = run(capsys, "--to", str(target))
    assert code == 0
    found = LINE.fullmatch(out.rstrip("\n"))
    assert found
    assert Path(found["path"]).parent == target.resolve()
    assert stat.S_IMODE(target.stat().st_mode) == 0o700
    assert not (tmp_path / "backups").exists()


def test_a_chosen_folder_that_already_exists_is_left_as_it_is(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "usb"
    target.mkdir(mode=0o755)
    target.chmod(0o755)
    assert run(capsys, "--to", str(target))[0] == 0
    assert stat.S_IMODE(target.stat().st_mode) == 0o755


def test_with_no_database_it_says_so_and_makes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = run(capsys)
    assert code == 2
    assert out == ""
    assert err.startswith("No database found at ")
    assert str(tmp_path / "erelong.db") in err
    assert list(tmp_path.iterdir()) == []  # no database, no backups folder


def test_a_postgres_server_is_pointed_to_pg_dump(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("DATABASE_URL", "ERELONG_DATABASE_URL"):
        monkeypatch.setenv(name, "postgresql://user:secret@db.example/erelong")
        code, out, err = run(capsys)
        monkeypatch.delenv(name)
        assert code == 2
        assert out == ""
        assert "SQLite" in err
        assert "pg_dump" in err
        assert "secret" not in err  # the address of the database is not printed
    assert list(tmp_path.iterdir()) == []


def test_an_explicit_sqlite_url_is_backed_up_too(
    family_data: Server,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ERELONG_DATABASE_URL", f"sqlite:///{tmp_path / 'erelong.db'}")
    assert run(capsys)[0] == 0


def test_a_copy_that_fails_the_integrity_check_is_removed_and_refused(
    family_data: Server,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(backup, "_integrity_ok", lambda path: False)
    code, out, err = run(capsys)
    assert (code, out) == (1, "")
    assert "integrity check" in err
    assert list((tmp_path / "backups").iterdir()) == []


# --- profile pictures are files, so a backup carries them too ----------------------------------


def _picture_family(make_server: Callable[..., Server]) -> tuple[Server, str, bytes]:
    """A household with the pictures switch on; Robin has a picture. Returns the server, Robin's
    id and the bytes the server serves for that picture."""
    server = make_server(features="pictures")
    done = server.client.post(
        "/api/v1/setup",
        json={
            "code": server.code,
            "household_name": "The Test House",
            "name": "Robin",
            "password": PASSWORD,
        },
    )
    assert done.status_code == 201
    robin = str(done.json()["member"]["id"])
    out = BytesIO()
    Image.new("RGB", (120, 90), (20, 140, 90)).save(out, "PNG")
    sent = server.client.put(
        f"/api/v1/members/{robin}/picture",
        content=out.getvalue(),
        headers={"Content-Type": "image/png"},
    )
    assert sent.status_code == 200, sent.text
    served = server.client.get(f"/api/v1/members/{robin}/picture")
    assert served.status_code == 200
    return server, robin, served.content


def test_a_backup_carries_the_pictures_in_a_private_folder_beside_the_copy(
    make_server: Callable[..., Server], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, robin, served = _picture_family(make_server)
    code, out, err = run(capsys)
    assert (code, err) == (0, "")
    found = LINE.fullmatch(out.rstrip("\n"))
    assert found, out  # still the one line
    assert out.count("\n") == 1
    copy = Path(found["path"])
    folder = copy.with_name(f"{copy.stem}-pictures")
    assert sorted(path.name for path in copy.parent.iterdir()) == sorted([copy.name, folder.name])
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert [path.name for path in folder.iterdir()] == [f"{robin}.webp"]
    assert stat.S_IMODE((folder / f"{robin}.webp").stat().st_mode) == 0o600
    assert (folder / f"{robin}.webp").read_bytes() == served


def test_a_folder_of_nothing_but_leftovers_makes_no_pictures_copy(
    family_data: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "pictures"
    folder.mkdir(mode=0o700)
    (folder / ".halfway.tmp").write_bytes(b"not a picture yet")
    _, out, _ = run(capsys)
    copy = Path(str(LINE.fullmatch(out.rstrip("\n"))["path"]))  # type: ignore[index]
    assert [path.name for path in copy.parent.iterdir()] == [copy.name]


def test_a_failed_backup_leaves_no_pictures_copy_behind(
    make_server: Callable[..., Server],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _picture_family(make_server)

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("the disk is full")

    monkeypatch.setattr(os, "fdopen", fail)
    code, out, err = run(capsys)
    assert (code, out) == (1, "")
    assert "disk is full" in err
    assert list((tmp_path / "backups").iterdir()) == []


def test_restoring_a_backup_into_a_fresh_data_folder_brings_the_picture_back(
    make_server: Callable[..., Server], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, robin, served = _picture_family(make_server)
    _, out, _ = run(capsys)
    copy = Path(str(LINE.fullmatch(out.rstrip("\n"))["path"]))  # type: ignore[index]

    # The restore of docs/home-server.md: the database copy becomes erelong.db, the pictures copy
    # becomes the pictures folder, in a data folder that has nothing else in it.
    fresh = tmp_path / "new-volume"
    fresh.mkdir()
    shutil.copyfile(copy, fresh / "erelong.db")
    shutil.copytree(copy.with_name(f"{copy.stem}-pictures"), fresh / "pictures")

    app = create_app(Settings(data_dir=fresh, features=["pictures"]))
    with TestClient(app, base_url=ORIGIN) as client:
        login = client.post("/api/v1/auth/login", json={"name": "Robin", "password": PASSWORD})
        assert login.status_code == 200
        address = login.json()["member"]["picture"]
        assert address and address.startswith(f"/api/v1/members/{robin}/picture?v=")
        got = client.get(address)
        assert got.status_code == 200
        assert got.content == served
        assert Image.open(BytesIO(got.content)).size == (256, 256)
