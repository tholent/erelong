"""Serves the built web app, falling back to its entry page for any path it has no file for."""

import mimetypes
from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

# The phone reads the manifest by this type; not every system's table of types lists it.
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("text/javascript", ".js")


class WebApp(StaticFiles):
    def __init__(self, directory: Path) -> None:
        super().__init__(directory=directory, html=True)

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or path.startswith(("api/", "_app/")):
                raise
            response = await super().get_response("index.html", scope)
        if response.status_code == 404 and not path.startswith(("api/", "_app/")):
            response = await super().get_response("index.html", scope)
        # Files under _app/immutable carry a hash of their content in the name; the rest is
        # looked at again every time.
        if "_app/immutable/" in path:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response
