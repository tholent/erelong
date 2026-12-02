"""``erelong backup``: a consistent copy of the built-in SQLite database (ADR-017).

It uses SQLite's own online backup, so the server can keep running and the copy is a single
moment's state: a write that is still in progress is either all in the copy or not in it at all.
The copy holds password hashes, so the file is private to its owner.

Profile pictures are files, not rows, so when there are any they are copied too: a folder next to
the database copy, named after it (``erelong-<time>-pictures``). With no pictures, no folder.
"""

import os
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from erelong import pictures
from erelong.config import Settings

BACKUP_DIR_MODE = 0o700
BACKUP_FILE_MODE = 0o600
# How long to wait for a writer to let go of the database before giving up.
LOCK_WAIT_SECONDS = 30.0


class BackupError(Exception):
    """A problem to tell the owner in plain words; ``exit_code`` 2 means nothing was attempted."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def _source(settings: Settings) -> Path:
    url = make_url(settings.resolved_database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise BackupError(
            "This command backs up the built-in SQLite database only. This server uses "
            "PostgreSQL: back it up with pg_dump instead.",
            2,
        )
    path = Path(url.database)
    if not path.is_file():
        raise BackupError(f"No database found at {path}.", 2)
    return path


def _integrity_ok(path: Path) -> bool:
    connection = sqlite3.connect(path)
    try:
        return connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    finally:
        connection.close()


def _copy_pictures(settings: Settings, copy: Path) -> None:
    """Copies the picture files beside the database copy, if there are any. Half-written files
    (the dot-named temporary ones) are left out; each copy is private from its first byte."""
    files = sorted(
        path
        for path in pictures.folder(settings).glob(f"*{pictures.SUFFIX}")
        if not path.name.startswith(".")
    )
    if not files:
        return
    target = copy.with_name(f"{copy.stem}-pictures")
    target.mkdir(mode=BACKUP_DIR_MODE)
    try:
        target.chmod(BACKUP_DIR_MODE)
        for picture in files:
            try:
                data = picture.read_bytes()
            except FileNotFoundError:  # removed this very moment
                continue
            descriptor = os.open(
                target / picture.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, BACKUP_FILE_MODE
            )
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise


def make_backup(settings: Settings, to: Path | None = None) -> tuple[Path, int]:
    """Copies the database into ``to`` (default: ``backups`` in the data folder), and the picture
    files beside it when there are any. Returns the database copy's path and its size in bytes."""
    source = _source(settings)
    folder = (to if to is not None else settings.data_dir / "backups").resolve()
    folder.mkdir(mode=BACKUP_DIR_MODE, parents=True, exist_ok=True)
    if to is None:
        folder.chmod(BACKUP_DIR_MODE)  # the folder erelong made for itself stays private
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    target = folder / f"erelong-{stamp}.db"
    try:
        # Created by hand, never over an older file, and private from its first byte.
        os.close(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, BACKUP_FILE_MODE))
    except FileExistsError as exc:
        raise BackupError(f"{target} already exists. Wait a second and run it again.") from exc
    target.chmod(BACKUP_FILE_MODE)
    try:
        # mode=rw never makes a database that is not there.
        origin = sqlite3.connect(f"file:{source}?mode=rw", uri=True, timeout=LOCK_WAIT_SECONDS)
        copy = sqlite3.connect(target)
        try:
            origin.backup(copy)
            # The server keeps its database in WAL mode; the copy is turned back into one plain
            # file, so it needs nothing beside it to open.
            copy.execute("PRAGMA journal_mode=DELETE")
        finally:
            copy.close()
            origin.close()
        if not _integrity_ok(target):
            raise BackupError(
                f"The copy at {target} failed SQLite's integrity check, so it was removed."
            )
        _copy_pictures(settings, target)
    except BaseException:
        target.unlink(missing_ok=True)
        for extra in ("-wal", "-shm", "-journal"):
            Path(f"{target}{extra}").unlink(missing_ok=True)
        raise
    return target, target.stat().st_size
