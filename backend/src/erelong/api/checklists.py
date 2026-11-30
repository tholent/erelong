"""Checklist items: the one checklist of a card, which on a trip card is the shopping list."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from erelong import access, announce
from erelong.api.checklist_schemas import (
    MAX_ITEMS,
    CheckedIn,
    ChecklistItemIn,
    ChecklistItemOut,
    ChecklistItemPatch,
)
from erelong.auth import CurrentMember, Db
from erelong.features import require_feature
from erelong.models import ChecklistItem
from erelong.problems import Problem
from erelong.timeutil import utcnow

router = APIRouter(
    prefix="/api/v1", tags=["checklists"], dependencies=[Depends(require_feature("cards"))]
)


def _in_order(db: Db, card_id: str) -> list[ChecklistItem]:
    return list(
        db.scalars(
            select(ChecklistItem)
            .where(ChecklistItem.card_id == card_id)
            .order_by(ChecklistItem.position, ChecklistItem.id)
        )
    )


def _resequence(items: list[ChecklistItem]) -> None:
    for index, item in enumerate(items):
        if item.position != index:
            item.position = index


@router.post("/cards/{card_id}/items", status_code=201)
def add_item(
    card_id: str, body: ChecklistItemIn, request: Request, member: CurrentMember, db: Db
) -> ChecklistItemOut:
    card, board = access.get_card(db, member, card_id)
    items = _in_order(db, card.id)
    if len(items) >= MAX_ITEMS:
        raise Problem(409, "too-many-items", f"A card holds at most {MAX_ITEMS} items.")
    item = ChecklistItem(card_id=card.id, text=body.text, position=len(items))
    db.add(item)
    at = len(items) if body.position is None else min(body.position, len(items))
    items.insert(at, item)
    _resequence(items)
    db.commit()
    announce.board_event(request, db, board, "item.created", card_id=card.id, item_id=item.id)
    return ChecklistItemOut.of(item)


@router.patch("/cards/{card_id}/items/{item_id}")
def change_item(
    card_id: str,
    item_id: str,
    body: ChecklistItemPatch,
    request: Request,
    member: CurrentMember,
    db: Db,
) -> ChecklistItemOut:
    item, card, board = access.get_item(db, member, card_id, item_id)
    if body.text is not None:
        item.text = body.text
    if body.position is not None:
        items = _in_order(db, card.id)
        items.remove(item)
        items.insert(min(body.position, len(items)), item)
        _resequence(items)
    db.commit()
    announce.board_event(request, db, board, "item.updated", card_id=card.id, item_id=item.id)
    return ChecklistItemOut.of(item)


@router.put("/cards/{card_id}/items/{item_id}/checked")
def tick_item(
    card_id: str,
    item_id: str,
    body: CheckedIn,
    request: Request,
    member: CurrentMember,
    db: Db,
) -> ChecklistItemOut:
    """The tick. It sets a state rather than flipping one, so a tick sent twice (a phone that
    sends again after a dead spot) changes nothing the second time and tells nobody (ADR-019). The
    card's own status is left alone: finishing a card is a separate act."""
    item, card, board = access.get_item(db, member, card_id, item_id)
    if item.checked != body.checked:
        item.checked = body.checked
        item.checked_at = utcnow() if body.checked else None
        db.commit()
        # A bool is state, not content, so it may ride on the event.
        announce.board_event(
            request,
            db,
            board,
            "checklist.item_checked",
            card_id=card.id,
            item_id=item.id,
            checked=body.checked,
        )
    return ChecklistItemOut.of(item)


@router.delete("/cards/{card_id}/items/{item_id}", status_code=204)
def delete_item(
    card_id: str, item_id: str, request: Request, member: CurrentMember, db: Db
) -> None:
    item, card, board = access.get_item(db, member, card_id, item_id)
    db.delete(item)
    db.flush()
    _resequence(_in_order(db, card.id))
    db.commit()
    announce.board_event(request, db, board, "item.deleted", card_id=card.id, item_id=item_id)
