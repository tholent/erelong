"""The live-update channel's in-process bus (M0 lays it down; features arrive from M1).

One server process serves one household, so a plain in-memory fan-out is enough (ADR-010: SQLite,
one process). ``audience`` is there from the start: later events about a private board name who may
hear them, and the stream never sends an event to anyone outside it.
"""

import asyncio
import contextlib
import json
from collections.abc import Iterable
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


class Subscription:
    def __init__(self, member_id: str) -> None:
        self.member_id = member_id
        self.queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=256)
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

    def subscribe(self, member_id: str) -> Subscription:
        subscription = Subscription(member_id)
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def publish(
        self, type: str, data: dict[str, Any] | None = None, audience: Iterable[str] | None = None
    ) -> None:
        """Safe to call from a route's worker thread or from the event loop."""
        event = Event(type, data or {}, None if audience is None else frozenset(audience))
        loop = self._loop
        if loop is None:
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            self._deliver(event)
        else:
            with contextlib.suppress(RuntimeError):  # the loop closed during shutdown
                loop.call_soon_threadsafe(self._deliver, event)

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
