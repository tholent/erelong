import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.orm import Session

from erelong.auth import COOKIE, CurrentMember, member_for_token
from erelong.events import EventBus

router = APIRouter(prefix="/api/v1/events", tags=["live"])

# How often an open stream checks that its login is still good.
RECHECK_SECONDS = 15.0


def _still_signed_in(engine, token: str | None) -> bool:  # type: ignore[no-untyped-def]
    with Session(engine) as db:
        return member_for_token(db, token) is not None


@router.get("/stream", response_class=EventSourceResponse)
async def stream(request: Request, member: CurrentMember) -> AsyncIterator[ServerSentEvent]:
    """The live-update stream. M0 lays down the channel; nothing is published on it yet.

    It opens with a ``ready`` event, then carries whatever the server publishes to this member. It
    ends when the member signs out or their login runs out.
    """
    bus: EventBus = request.app.state.bus
    engine = request.app.state.engine
    token = request.cookies.get(COOKIE)
    subscription = bus.subscribe(member.id)
    try:
        yield ServerSentEvent(event="ready", data={"member_id": member.id}, retry=3000)
        while not subscription.dropped:
            try:
                event = await asyncio.wait_for(subscription.queue.get(), timeout=RECHECK_SECONDS)
            except TimeoutError:
                if not await run_in_threadpool(_still_signed_in, engine, token):
                    return
                continue
            yield ServerSentEvent(event=event.type, id=event.id, raw_data=event.payload())
    finally:
        bus.unsubscribe(subscription)
