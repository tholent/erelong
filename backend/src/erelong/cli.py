"""``erelong serve``: run the server."""

import argparse
import sys

import uvicorn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="erelong")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the server")
    serve.add_argument("--host", default="0.0.0.0")  # noqa: S104 - it runs in a container
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.command == "serve":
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
