"""``erelong serve``: run the server."""

import argparse
import sys

import uvicorn

from erelong.config import Settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="erelong")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the server")
    serve.add_argument("--host", default="0.0.0.0")  # noqa: S104 - it runs in a container
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.command == "serve":
        # One process, on purpose: live updates assume it (ADR-010). Forwarded headers are
        # believed only from ERELONG_TRUSTED_PROXIES.
        uvicorn.run(
            "erelong.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            proxy_headers=True,
            forwarded_allow_ips=Settings().trusted_proxies,
            log_level="info",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
