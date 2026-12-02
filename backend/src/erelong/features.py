"""Feature switches (ADR-014): read from the server's settings and reported over the API.

A new feature members can see lands switched off, and is switched on once Chris Wells approves how
it looks. The login page is not behind a switch. Register a feature by adding it to ``KNOWN``.
"""

from collections.abc import Callable, Mapping

from fastapi import Request

from erelong.problems import Problem

# name -> what it switches. M1 lands all of these switched off (ADR-014, bbq Q7).
KNOWN: dict[str, str] = {
    "boards": "boards, columns, sharing, hide for me and the cards-or-checklist view",
    "cards": "cards, checklists, assignees, due dates, the done list and trip cards",
    "today": "the Today list",
    "password-reset": "an adult setting a new password for another member (ADR-018)",
    "appearance": "each person's look and colour, ADR-024",
    "trips": "the trip view: a shopping run to tick off in the shop, and the next trip",
    "offline": "open trip cards and boards with no signal; ticks wait on the phone, ADR-019",
    "install": "the manifest and service worker, so a phone can keep erelong on its home screen",
    "views": "the screens to choose cards or checklist, hide for yourself, and the done list",
    "sharing": "the 'who sees what' page for boards",
    "pictures": "profile pictures: upload, storage and showing them beside a name",
}

# A switch that only works when others are on. The server will not start with the first on and any
# of the others off, so a half-built set of screens cannot be reached by a typo.
REQUIRES: dict[str, tuple[str, ...]] = {
    "cards": ("boards",),
    "today": ("cards",),
    "trips": ("cards",),
    "offline": ("cards",),
    "views": ("cards",),
    "sharing": ("boards",),
}


class UnknownFeatureError(ValueError):
    pass


class MissingFeatureError(ValueError):
    pass


class Features:
    def __init__(self, known: Mapping[str, str], on: list[str]) -> None:
        unknown = sorted(set(on) - set(known))
        if unknown:
            raise UnknownFeatureError(
                f"ERELONG_FEATURES names switches that do not exist: {', '.join(unknown)}"
            )
        missing = sorted(
            f"{name} needs {need}"
            for name in set(on)
            for need in REQUIRES.get(name, ())
            if need not in on
        )
        if missing:
            raise MissingFeatureError(
                "ERELONG_FEATURES switches a feature on without what it needs: "
                + "; ".join(missing)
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
