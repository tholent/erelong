"""Cards: making, reading, changing, moving, finishing and hiding them, and the done list.

A board that has a done column keeps one rule: a card is done exactly when it sits in that column.
Moving a card in or out of the column, and the done endpoint, all keep it. On a board with no done
column a card's status changes only through the done endpoint. There is no card delete yet.
"""

import base64
import binascii
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import Select, and_, case, delete, func, or_, select

from erelong import access, announce
from erelong.api.card_schemas import (
    CardDetailOut,
    CardOut,
    CardPatchIn,
    DoneIn,
    DonePageOut,
    HiddenIn,
    MoveIn,
    NewCardIn,
    NextTripIn,
)
from erelong.api.checklist_schemas import ChecklistItemOut
from erelong.auth import CurrentMember, Db
from erelong.features import require_feature
from erelong.models import (
    DONE,
    OPEN,
    TRIP,
    Board,
    BoardColumn,
    Card,
    CardAssignee,
    CardHide,
    ChecklistItem,
    Member,
)
from erelong.problems import Problem
from erelong.timeutil import utcnow

router = APIRouter(
    prefix="/api/v1", tags=["cards"], dependencies=[Depends(require_feature("cards"))]
)

IncludeHidden = Annotated[bool, Query()]


def _columns(db: Db, board: Board) -> list[BoardColumn]:
    return list(
        db.scalars(
            select(BoardColumn)
            .where(BoardColumn.board_id == board.id)
            .order_by(BoardColumn.position, BoardColumn.id)
        )
    )


def _done_column(columns: list[BoardColumn]) -> BoardColumn | None:
    return next((column for column in columns if column.is_done), None)


def _first_open(columns: list[BoardColumn]) -> BoardColumn:
    for column in columns:
        if not column.is_done:
            return column
    raise Problem(409, "no-open-column", "This board has no column for open cards.")


def _column_of(columns: list[BoardColumn], column_id: str) -> BoardColumn:
    """A column of THIS board; the id of any other board's column is just a bad value."""
    for column in columns:
        if column.id == column_id:
            return column
    raise Problem(422, "bad-column", "That column is not on this board.")


def _place(db: Db, card: Card, column: BoardColumn, index: int | None) -> None:
    """Put the card in the column at ``index`` (clamped; None is the bottom), leaving the column's
    positions 0..n-1."""
    others = list(
        db.scalars(
            select(Card)
            .where(Card.column_id == column.id, Card.id != card.id)
            .order_by(Card.position, Card.id)
        )
    )
    others.insert(len(others) if index is None else max(0, min(index, len(others))), card)
    card.column_id = column.id
    for position, one in enumerate(others):
        one.position = position


def _close_gap(db: Db, column_id: str, left: Card) -> None:
    rest = db.scalars(
        select(Card)
        .where(Card.column_id == column_id, Card.id != left.id)
        .order_by(Card.position, Card.id)
    )
    for position, one in enumerate(rest):
        one.position = position


def _check_assignees(db: Db, board: Board, assignee_ids: list[str]) -> set[str]:
    chosen = set(assignee_ids)
    if not chosen <= access.audience(db, board):
        raise Problem(
            422, "assignee-cannot-see-board", "That card cannot be given to one of those people."
        )
    return chosen


def _outs(db: Db, member: Member, cards: list[Card]) -> list[CardOut]:
    """Cards with their assignees, the caller's own hide and the checklist counts, in three queries
    however many cards there are."""
    if not cards:
        return []
    ids = [card.id for card in cards]
    counts = {
        row.card_id: (row.total, row.checked)
        for row in db.execute(
            select(
                ChecklistItem.card_id,
                func.count().label("total"),
                func.coalesce(func.sum(case((ChecklistItem.checked, 1), else_=0)), 0).label(
                    "checked"
                ),
            )
            .where(ChecklistItem.card_id.in_(ids))
            .group_by(ChecklistItem.card_id)
        )
    }
    assignees: dict[str, list[str]] = {}
    for card_id, member_id in db.execute(
        select(CardAssignee.card_id, CardAssignee.member_id).where(CardAssignee.card_id.in_(ids))
    ):
        assignees.setdefault(card_id, []).append(member_id)
    hidden = set(
        db.scalars(
            select(CardHide.card_id).where(
                CardHide.card_id.in_(ids), CardHide.member_id == member.id
            )
        )
    )
    return [
        CardOut.of(
            card,
            assignee_ids=assignees.get(card.id, []),
            hidden=card.id in hidden,
            total=counts.get(card.id, (0, 0))[0],
            checked=counts.get(card.id, (0, 0))[1],
        )
        for card in cards
    ]


def _out(db: Db, member: Member, card: Card) -> CardOut:
    return _outs(db, member, [card])[0]


def _detail(db: Db, member: Member, card: Card) -> CardDetailOut:
    items = db.scalars(
        select(ChecklistItem)
        .where(ChecklistItem.card_id == card.id)
        .order_by(ChecklistItem.position, ChecklistItem.id)
    )
    return CardDetailOut(
        **_out(db, member, card).model_dump(), items=[ChecklistItemOut.of(item) for item in items]
    )


def _say(request: Request, db: Db, board: Board, type: str, card: Card) -> None:
    announce.board_event(request, db, board, type, card_id=card.id, column_id=card.column_id)


def _visible_only(query: Select[Any], member: Member, include_hidden: bool) -> Select[Any]:
    if include_hidden:
        return query
    return query.where(
        ~select(CardHide.card_id)
        .where(CardHide.card_id == Card.id, CardHide.member_id == member.id)
        .exists()
    )


@router.get("/boards/{board_id}/cards")
def list_cards(
    board_id: str, member: CurrentMember, db: Db, include_hidden: IncludeHidden = False
) -> list[CardOut]:
    board = access.get_board(db, member, board_id)
    query = (
        select(Card)
        .join(BoardColumn, BoardColumn.id == Card.column_id)
        .where(Card.board_id == board.id, Card.status == OPEN)
        .order_by(BoardColumn.position, Card.position, Card.id)
    )
    return _outs(db, member, list(db.scalars(_visible_only(query, member, include_hidden))))


@router.post("/boards/{board_id}/cards", status_code=201)
def create_card(
    board_id: str, body: NewCardIn, request: Request, member: CurrentMember, db: Db
) -> CardDetailOut:
    board = access.get_board(db, member, board_id)
    columns = _columns(db, board)
    column = (
        _column_of(columns, body.column_id) if body.column_id is not None else _first_open(columns)
    )
    assignees = _check_assignees(db, board, body.assignee_ids)
    finished = column.is_done
    card = Card(
        board_id=board.id,
        column_id=column.id,
        type=body.type,
        content={"title": body.title, "description": body.description},
        position=db.scalar(
            select(func.count()).select_from(Card).where(Card.column_id == column.id)
        )
        or 0,
        due_at=body.due_at,
        labels=list(body.labels),
        status=DONE if finished else OPEN,
        done_at=utcnow() if finished else None,
        created_by=member.id,
    )
    db.add(card)
    db.flush()
    db.add_all(CardAssignee(card_id=card.id, member_id=one) for one in assignees)
    db.add_all(
        ChecklistItem(card_id=card.id, text=text, position=index)
        for index, text in enumerate(body.items)
    )
    db.commit()
    _say(request, db, board, "card.created", card)
    return _detail(db, member, card)


@router.get("/cards/{card_id}")
def read_card(card_id: str, member: CurrentMember, db: Db) -> CardDetailOut:
    card, _board = access.get_card(db, member, card_id)
    return _detail(db, member, card)


@router.patch("/cards/{card_id}")
def change_card(
    card_id: str, body: CardPatchIn, request: Request, member: CurrentMember, db: Db
) -> CardDetailOut:
    card, board = access.get_card(db, member, card_id)
    sent = body.model_fields_set
    if not sent:
        return _detail(db, member, card)
    assignees = (
        _check_assignees(db, board, body.assignee_ids) if body.assignee_ids is not None else None
    )
    if body.title is not None or body.description is not None:
        card.content = {
            "title": card.content["title"] if body.title is None else body.title,
            "description": card.content["description"]
            if body.description is None
            else body.description,
        }
    if "due_at" in sent:
        card.due_at = body.due_at
    if body.labels is not None:
        card.labels = list(body.labels)
    if body.type is not None:
        card.type = body.type
    if assignees is not None:
        db.execute(delete(CardAssignee).where(CardAssignee.card_id == card.id))
        db.add_all(CardAssignee(card_id=card.id, member_id=one) for one in assignees)
    card.updated_at = utcnow()
    db.commit()
    _say(request, db, board, "card.updated", card)
    return _detail(db, member, card)


@router.put("/cards/{card_id}/done")
def set_done(
    card_id: str, body: DoneIn, request: Request, member: CurrentMember, db: Db
) -> CardDetailOut:
    card, board = access.get_card(db, member, card_id)
    columns = _columns(db, board)
    done_column = _done_column(columns)
    was = card.column_id
    events: list[str] = []
    if body.done and card.status != DONE:
        card.status = DONE
        card.done_at = utcnow()
        events.append("card.completed")
        if done_column is not None and card.column_id != done_column.id:
            _place(db, card, done_column, 0)
            _close_gap(db, was, card)
            events.insert(0, "card.moved")
    elif not body.done and card.status == DONE:
        target = _first_open(columns) if done_column and card.column_id == done_column.id else None
        card.status = OPEN
        card.done_at = None
        events.append("card.updated")
        if target is not None:
            _place(db, card, target, None)
            _close_gap(db, was, card)
            events.insert(0, "card.moved")
    if events:
        card.updated_at = utcnow()
        db.commit()
        for type in events:
            _say(request, db, board, type, card)
    return _detail(db, member, card)


@router.post("/cards/{card_id}/move")
def move_card(
    card_id: str, body: MoveIn, request: Request, member: CurrentMember, db: Db
) -> CardDetailOut:
    card, board = access.get_card(db, member, card_id)
    columns = _columns(db, board)
    column = _column_of(columns, body.column_id)
    done_column = _done_column(columns)
    before = (card.column_id, card.position)
    was = card.column_id
    _place(db, card, column, body.index)
    if was != column.id:
        _close_gap(db, was, card)
    events = ["card.moved"] if before != (card.column_id, card.position) else []
    if column.is_done and card.status != DONE:
        card.status = DONE
        card.done_at = utcnow()
        events.append("card.completed")
    elif done_column is not None and was == done_column.id and column.id != was:
        card.status = OPEN
        card.done_at = None
        events.append("card.updated")
    if events:
        card.updated_at = utcnow()
        db.commit()
        for type in events:
            _say(request, db, board, type, card)
    return _detail(db, member, card)


@router.put("/cards/{card_id}/hidden")
def set_hidden(
    card_id: str, body: HiddenIn, request: Request, member: CurrentMember, db: Db
) -> CardOut:
    card, board = access.get_card(db, member, card_id)
    row = db.get(CardHide, (card.id, member.id))
    if body.hidden and row is None:
        db.add(CardHide(card_id=card.id, member_id=member.id))
    elif not body.hidden and row is not None:
        db.delete(row)
    else:
        return _out(db, member, card)
    db.commit()
    announce.to_members(request, {member.id}, "card.pref", board_id=board.id, card_id=card.id)
    return _out(db, member, card)


def _encode(when: datetime | None, card_id: str) -> str:
    stamp = when.isoformat() if when else ""
    return base64.urlsafe_b64encode(f"{stamp}|{card_id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, str]:
    try:
        text = base64.urlsafe_b64decode(cursor.encode()).decode()
        stamp, card_id = text.split("|")
        when = datetime.fromisoformat(stamp)
    except (ValueError, UnicodeError, binascii.Error) as exc:
        raise Problem(422, "bad-cursor", "That page marker is not valid.") from exc
    if when.tzinfo is None or not card_id:
        raise Problem(422, "bad-cursor", "That page marker is not valid.")
    return when, card_id


@router.get("/boards/{board_id}/done")
def done_list(
    board_id: str,
    member: CurrentMember,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: str | None = None,
    include_hidden: IncludeHidden = False,
) -> DonePageOut:
    board = access.get_board(db, member, board_id)
    query = select(Card).where(Card.board_id == board.id, Card.status == DONE)
    if cursor is not None:
        when, last_id = _decode(cursor)
        # Two cards finished in the same instant are told apart by id, so no page skips or repeats.
        query = query.where(or_(Card.done_at < when, and_(Card.done_at == when, Card.id < last_id)))
    query = _visible_only(query, member, include_hidden)
    rows = list(db.scalars(query.order_by(Card.done_at.desc(), Card.id.desc()).limit(limit + 1)))
    page = rows[:limit]
    return DonePageOut(
        cards=_outs(db, member, page),
        next_cursor=_encode(page[-1].done_at, page[-1].id) if len(rows) > limit else None,
    )


@router.post("/cards/{card_id}/next-trip", status_code=201)
def next_trip(
    card_id: str, body: NextTripIn, request: Request, member: CurrentMember, db: Db
) -> CardDetailOut:
    """The next shopping trip: a new trip card that starts with what was not ticked on this one."""
    old, board = access.get_card(db, member, card_id)
    if old.type != TRIP:
        raise Problem(409, "not-a-trip", "Only a trip card can start a next trip.")
    columns = _columns(db, board)
    column = _column_of(columns, old.column_id)
    if column.is_done:
        column = _first_open(columns)
    left_over = db.scalars(
        select(ChecklistItem.text)
        .where(ChecklistItem.card_id == old.id, ChecklistItem.checked.is_(False))
        .order_by(ChecklistItem.position, ChecklistItem.id)
    )
    card = Card(
        board_id=board.id,
        column_id=column.id,
        type=TRIP,
        content={"title": body.title, "description": ""},
        position=db.scalar(
            select(func.count()).select_from(Card).where(Card.column_id == column.id)
        )
        or 0,
        labels=[],
        status=OPEN,
        created_by=member.id,
    )
    db.add(card)
    db.flush()
    db.add_all(
        ChecklistItem(card_id=card.id, text=text, position=index)
        for index, text in enumerate(left_over)
    )
    db.commit()
    _say(request, db, board, "card.created", card)
    return _detail(db, member, card)
