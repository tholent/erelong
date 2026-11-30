"""Feature switches (ADR-014): read from the server's settings and reported over the API.

A new feature members can see lands switched off, and is switched on once Chris Wells approves how
it looks. The login page is not behind a switch. Register a feature by adding it to ``KNOWN``.
"""

from collections.abc import Callable, Mapping

from fastapi import Request

from erelong.problems import Problem

# name -> what it switches. Empty in M0: nothing yet has a switch.
KNOWN: dict[str, str] = {}


class UnknownFeatureError(ValueError):
    pass


class Features:
    def __init__(self, known: Mapping[str, str], on: list[str]) -> None:
        unknown = sorted(set(on) - set(known))
        if unknown:
            raise UnknownFeatureError(
                f"ERELONG_FEATURES names switches that do not exist: {', '.join(unknown)}"
            )
        self.known = dict(known)
        self.on = set(on)

    def is_on(self, name: str) -> bool:
        if name not in self.known:
            raise UnknownFeatureError(name)
        return name in self.on

    def as_dict(self) -> dict[str, bool]:
        return {name: name in self.on for name in sorted(self.known)}


def require_feature(name: str) -> Callable[[Request], None]:
    """A route dependency: the endpoint answers 404 while its feature is switched off."""

    def check(request: Request) -> None:
        features: Features = request.app.state.features
        if not features.is_on(name):
            raise Problem(404, "feature-off", "Not found.")

    return check
