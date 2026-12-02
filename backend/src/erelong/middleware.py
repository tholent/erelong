"""Headers on every response, and the check that stops other sites making changes for a signed-in
browser. SameSite=Lax on the cookie is the first wall; this is the second."""

import contextlib
import ipaddress
import json
import logging
import re
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from erelong.pictures import MAX_BYTES as MAX_PICTURE_BODY
from erelong.problems import PROBLEM_JSON, TYPE_BASE

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Nothing the app accepts is bigger than a short form; this keeps a stranger from making the server
# read and parse a huge body before it has even checked who is asking.
MAX_BODY = 64 * 1024
# The one route that takes a larger body: a profile picture (at most 1 MiB, ADR-024).
PICTURE_ROUTE = re.compile(r"/api/v1/members/[^/]+/picture")

log = logging.getLogger("erelong")


class _TooLargeError(Exception):
    pass


def _problem(status: int, slug: str, title: str) -> tuple[bytes, list[tuple[bytes, bytes]]]:
    body = json.dumps({"type": TYPE_BASE + slug, "title": title, "status": status}).encode()
    return body, [
        (b"content-type", PROBLEM_JSON.encode()),
        (b"content-length", str(len(body)).encode()),
    ]


class ProxyWarning:
    """Says so, once, when a visitor from outside the trusted proxies sends proxy headers.

    That is what an ordinary visitor looks like when erelong sits behind a reverse proxy that is
    not listed in ERELONG_TRUSTED_PROXIES: every visitor then looks like the proxy, they all share
    one set of login limits, and cookies are not marked Secure. The warning names the fix.
    """

    def __init__(self, app: ASGIApp, trusted: str) -> None:
        self.app = app
        self.everyone = trusted.strip() == "*"
        self.networks = []
        for part in trusted.split(","):
            part = part.strip()
            if part and part != "*":
                # A host name is not an address; there is nothing to match it against here.
                with contextlib.suppress(ValueError):
                    self.networks.append(ipaddress.ip_network(part, strict=False))
        self.warned = False

    def _trusts(self, peer: str) -> bool:
        if self.everyone:
            return True
        try:
            address = ipaddress.ip_address(peer)
        except ValueError:
            return False
        return any(address in network for network in self.networks)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and not self.warned and scope.get("client"):
            headers = Headers(scope=scope)
            peer = scope["client"][0]
            if (
                "x-forwarded-for" in headers or "x-forwarded-proto" in headers
            ) and not self._trusts(peer):
                self.warned = True
                log.warning(
                    "A request from %s carried X-Forwarded-* headers, which are ignored because "
                    "that address is not in ERELONG_TRUSTED_PROXIES. If erelong runs behind a "
                    "reverse proxy, set ERELONG_TRUSTED_PROXIES to the proxy's address; until "
                    "then every visitor looks like the proxy and shares one set of login limits.",
                    peer,
                )
        await self.app(scope, receive, send)


class SecurityMiddleware:
    def __init__(self, app: ASGIApp, trusted_origins: list[str]) -> None:
        self.app = app
        self.trusted = {origin.rstrip("/").lower() for origin in trusted_origins}

    def _same_origin(self, headers: Headers) -> bool:
        origin = headers.get("origin")
        if origin is not None and origin.rstrip("/").lower() in self.trusted:
            return True  # named in the settings, whatever the browser says about the site
        fetch_site = headers.get("sec-fetch-site")
        if fetch_site is not None and fetch_site not in ("same-origin", "none"):
            return False
        if origin is None:
            return True  # not a browser page: curl, a script, a native client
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
        limit = (
            MAX_PICTURE_BODY
            if scope["method"] == "PUT" and PICTURE_ROUTE.fullmatch(path)
            else MAX_BODY
        )
        if is_api and scope["method"] not in SAFE_METHODS and not self._same_origin(headers):
            body, out = _problem(403, "cross-site", "That request came from another site.")
            await send({"type": "http.response.start", "status": 403, "headers": out})
            await send({"type": "http.response.body", "body": body})
            return
        if is_api and int(headers.get("content-length", "0") or 0) > limit:
            body, out = _problem(413, "too-large", "That request is too big.")
            await send({"type": "http.response.start", "status": 413, "headers": out})
            await send({"type": "http.response.body", "body": body})
            return

        received = 0

        async def counted() -> Message:
            nonlocal received
            message = await receive()
            if is_api and message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _TooLargeError
            return message

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out["X-Content-Type-Options"] = "nosniff"
                out["Referrer-Policy"] = "same-origin"
                out["X-Frame-Options"] = "DENY"
                if is_api and "cache-control" not in out:
                    out["Cache-Control"] = "no-store"
            await send(message)

        started = False

        async def tracked(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send_with_headers(message)

        try:
            await self.app(scope, counted, tracked)
        except _TooLargeError:
            if started:
                raise
            body, out = _problem(413, "too-large", "That request is too big.")
            await send_with_headers({"type": "http.response.start", "status": 413, "headers": out})
            await send({"type": "http.response.body", "body": body})
