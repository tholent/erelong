"""Today: the caller's own list of cards that matter now (P1, ADR-023)."""

from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from erelong import access
from erelong.api.today_schemas import TodayCardOut, TodayOut
from erelong.auth import CurrentMember, Db
from erelong.features import require_feature
from erelong.models import (
    OPEN,
    Board,
    BoardPref,
    Card,
    CardAssignee,
    CardHide,
    ChecklistItem,
)
from erelong.timeutil import utcnow
from erelong.today import order_for_today

router = APIRouter(
    prefix="/api/v1", tags=["today"], dependencies=[Depends(require_feature("today"))]
)


@router.get("/today")
def today(
    member: CurrentMember, db: Db, limit: Annotated[int, Query(ge=1, le=100)] = 7
) -> TodayOut:
    """The member's open cards, in the order of ``order_for_today``. 'Show more' is the same call
    with a bigger limit. Sight of the board is checked here, in the query, so a card on a board the
    member has lost sight of is gone even if an old assignment lingers."""
    hidden_card = select(CardHide.card_id).where(CardHide.member_id == member.id)
    hidden_board = select(BoardPref.board_id).where(
        BoardPref.member_id == member.id, BoardPref.hidden
    )
    rows = db.execute(
        select(Card, Board.name)
        .join(Board, Board.id == Card.board_id)
        .join(CardAssignee, CardAssignee.card_id == Card.id)
        .where(
            CardAssignee.member_id == member.id,
            Card.status == OPEN,
            access.can_see(member),
            Card.id.not_in(hidden_card),
            Board.id.not_in(hidden_board),
        )
    ).all()
    board_names = {card.id: name for card, name in rows}
    ordered = order_for_today([card for card, _ in rows])
    page = ordered[:limit]
    ids = [card.id for card in page]

    totals: dict[str, int] = defaultdict(int)
    checked: dict[str, int] = defaultdict(int)
    assignees: dict[str, list[str]] = defaultdict(list)
    if ids:
        for card_id, total, ticked in db.execute(
            select(
                ChecklistItem.card_id,
                func.count(),
                func.count().filter(ChecklistItem.checked),
            )
            .where(ChecklistItem.card_id.in_(ids))
            .group_by(ChecklistItem.card_id)
        ):
            totals[card_id], checked[card_id] = total, ticked
        for card_id, member_id in db.execute(
            select(CardAssignee.card_id, CardAssignee.member_id)
            .where(CardAssignee.card_id.in_(ids))
            .order_by(CardAssignee.member_id)
        ):
            assignees[card_id].append(member_id)

    now = utcnow()
    return TodayOut(
        cards=[
            TodayCardOut(
                id=card.id,
                board_id=card.board_id,
                board_name=board_names[card.id],
                column_id=card.column_id,
                type=card.type,
                title=card.content["title"],
                due_at=card.due_at,
                overdue=card.due_at is not None and card.due_at < now,
                assignee_ids=assignees[card.id],
                items_total=totals[card.id],
                items_checked=checked[card.id],
            )
            for card in page
        ],
        total=len(ordered),
        shown=len(page),
        more=len(ordered) > len(page),
    )
