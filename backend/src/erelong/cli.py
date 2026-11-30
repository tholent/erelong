"""``erelong serve`` runs the server; ``erelong backup`` copies its database (ADR-017)."""

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

import uvicorn

from erelong.backup import BackupError, make_backup
from erelong.config import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="erelong")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the server")
    serve.add_argument("--host", default="0.0.0.0")  # noqa: S104 - it runs in a container
    serve.add_argument("--port", type=int, default=8000)
    backup = commands.add_parser(
        "backup", help="copy the SQLite database to a file, while the server runs"
    )
    backup.add_argument(
        "--to", type=Path, help="folder for the copy (default: backups in the data folder)"
    )
    args = parser.parse_args(argv)
    if args.command == "backup":
        try:
            path, size = make_backup(Settings(), args.to)
        except BackupError as error:
            print(error, file=sys.stderr)
            return error.exit_code
        except (OSError, sqlite3.Error) as error:
            print(f"The backup failed: {error}", file=sys.stderr)
            return 1
        print(f"backup ok {path} {size} bytes")
        return 0
    if args.command == "serve":
        # The app's own log lines (which host names it answers to, that it is ready) go to the log.
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
        # One process, on purpose: live updates assume it (ADR-010).
        uvicorn.run(
            "erelong.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            proxy_headers=False,  # the app applies them itself, from ERELONG_TRUSTED_PROXIES
            log_level="info",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
