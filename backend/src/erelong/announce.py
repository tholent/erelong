"""Tells the live-update stream about a change on a board, to the people who may see that board.

Call it after the change is committed. An event carries only ids and a type, never the card's words,
and goes only to the members who can see the board at that moment (``access.audience``), so the
stream cannot say a thing about a board its listener may not see. The client asks the API for the
current state when it hears one.
"""

from fastapi import Request
from sqlalchemy.orm import Session

from erelong import access
from erelong.models import Board


def board_event(
    request: Request, db: Session, board: Board, type: str, **ids: str | bool | None
) -> None:
    # Who may see it is read as it is now, not as the request first found it: someone may have been
    # taken off the board while this request ran.
    db.refresh(board)
    data = {"board_id": board.id, **{key: value for key, value in ids.items() if value is not None}}
    request.app.state.bus.publish(type, data, audience=access.audience(db, board))


def to_members(request: Request, member_ids: set[str], type: str, **ids: str) -> None:
    """For a change only some people need to hear about: those who lost sight of a board, or one
    member's own settings (so their other devices follow)."""
    request.app.state.bus.publish(type, dict(ids), audience=member_ids)
