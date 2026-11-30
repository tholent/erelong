"""Headers on every response, and the check that stops other sites making changes for a signed-in
browser. SameSite=Lax on the cookie is the first wall; this is the second."""

import json
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from erelong.problems import PROBLEM_JSON, TYPE_BASE

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class SecurityMiddleware:
    def __init__(self, app: ASGIApp, trusted_origins: list[str]) -> None:
        self.app = app
        self.trusted = {origin.rstrip("/").lower() for origin in trusted_origins}

    def _same_origin(self, headers: Headers) -> bool:
        fetch_site = headers.get("sec-fetch-site")
        if fetch_site is not None and fetch_site not in ("same-origin", "none"):
            return False
        origin = headers.get("origin")
        if origin is None:
            return True  # not a browser page: curl, a script, a native client
        if origin.rstrip("/").lower() in self.trusted:
            return True
        netloc = urlsplit(origin).netloc.lower()
        hosts = {headers.get("host", "").lower(), headers.get("x-forwarded-host", "").lower()}
        return bool(netloc) and netloc in hosts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        path: str = scope["path"]
        is_api = path.startswith("/api/") or path == "/healthz"
        if is_api and scope["method"] not in SAFE_METHODS and not self._same_origin(headers):
            body = json.dumps(
                {
                    "type": TYPE_BASE + "cross-site",
                    "title": "That request came from another site.",
                    "status": 403,
                }
            ).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [
                        (b"content-type", PROBLEM_JSON.encode()),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out["X-Content-Type-Options"] = "nosniff"
                out["Referrer-Policy"] = "same-origin"
                out["X-Frame-Options"] = "DENY"
                if is_api and "cache-control" not in out:
                    out["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_with_headers)
