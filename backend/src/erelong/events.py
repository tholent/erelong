"""The live-update channel's in-process bus (M0 lays it down; features arrive from M1).

One server process serves one household, so a plain in-memory fan-out is enough (ADR-010: SQLite,
one process). ``audience`` is there from the start: later events about a private board name who may
hear them, and the stream never sends an event to anyone outside it.
"""

import asyncio
import contextlib
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from erelong.ids import new_id


@dataclass(frozen=True)
class Event:
    type: str
    data: dict[str, Any] = field(default_factory=dict)
    # Member ids that may hear it; None means every member of the household.
    audience: frozenset[str] | None = None
    id: str = field(default_factory=new_id)

    def payload(self) -> str:
        return json.dumps(self.data, separators=(",", ":"))


class _Everyone:
    """Marks an event meant for the whole household. Naming it is a choice, never a default."""

    def __repr__(self) -> str:
        return "EVERYONE"


EVERYONE = _Everyone()


class Subscription:
    def __init__(self, member_id: str, token_hash: str) -> None:
        self.member_id = member_id
        self.token_hash = token_hash  # which login opened it, so that login's end can close it
        # None is the signal to close: the login ended or the member was removed.
        self.queue: asyncio.Queue[Event | None] = asyncio.Queue(maxsize=256)
        self.dropped = False


class EventBus:
    def __init__(self) -> None:
        self._subscriptions: set[Subscription] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @property
    def subscriber_count(self) -> int:
        return len(self._subscriptions)

    def subscribe(self, member_id: str, token_hash: str) -> Subscription:
        subscription = Subscription(member_id, token_hash)
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def publish(
        self, type: str, data: dict[str, Any] | None, *, audience: Iterable[str] | _Everyone
    ) -> None:
        """Safe to call from a route's worker thread or from the event loop. Who may hear it must be
        said: ``audience=EVERYONE`` or the member ids, so a private event cannot go out to all by
        leaving something off."""
        event = Event(
            type, data or {}, None if isinstance(audience, _Everyone) else frozenset(audience)
        )
        self._run(self._deliver, event)

    def close(
        self, member_id: str, *, only_token: str | None = None, keep_token: str | None = None
    ) -> None:
        """End a member's open streams now: all of them, or only one login's, or all but one."""
        self._run(self._close, member_id, only_token, keep_token)

    def _run(self, function: Callable[..., None], *args: Any) -> None:
        loop = self._loop
        if loop is None:
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            function(*args)
        else:
            with contextlib.suppress(RuntimeError):  # the loop closed during shutdown
                loop.call_soon_threadsafe(function, *args)

    def _close(self, member_id: str, only_token: str | None, keep_token: str | None) -> None:
        for subscription in list(self._subscriptions):
            if subscription.member_id != member_id:
                continue
            if only_token is not None and subscription.token_hash != only_token:
                continue
            if keep_token is not None and subscription.token_hash == keep_token:
                continue
            self._subscriptions.discard(subscription)
            subscription.dropped = True
            # Make room if the queue is full, so the close signal always gets in.
            while True:
                try:
                    subscription.queue.put_nowait(None)
                    break
                except asyncio.QueueFull:
                    subscription.queue.get_nowait()

    def _deliver(self, event: Event) -> None:
        for subscription in list(self._subscriptions):
            if event.audience is not None and subscription.member_id not in event.audience:
                continue
            try:
                subscription.queue.put_nowait(event)
            except asyncio.QueueFull:
                # A client that cannot keep up is cut off; it reconnects and asks for the
                # current state, which is what a reconnecting client does anyway.
                subscription.dropped = True
                self._subscriptions.discard(subscription)
