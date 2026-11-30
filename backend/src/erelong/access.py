"""Who may see a board (ADR-010, M1). Every route that reaches a board, or anything on one, goes
through this module, so there is one rule to read, test and review.

The rule: a board is seen by everyone in the household (``household``), by its owner only
(``private``), or by its owner and the members it is shared with (``shared``). Nobody else sees it,
whatever their role: an adult has no more sight of another member's board than a child has. A board
someone may not see answers 404, exactly as one that does not exist, so its existence is not given
away.
"""

from sqlalchemy import ColumnElement, and_, delete, exists, or_, select, update
from sqlalchemy.orm import Session

from erelong.models import (
    ADULT,
    HOUSEHOLD,
    PRIVATE,
    SHARED,
    Board,
    BoardPref,
    BoardShare,
    Card,
    CardAssignee,
    CardHide,
    ChecklistItem,
    Member,
)
from erelong.problems import Problem

NO_SUCH_BOARD = Problem(404, "not-found", "No such board.")
NO_SUCH_CARD = Problem(404, "not-found", "No such card.")


def can_see(member: Member) -> ColumnElement[bool]:
    """A SQL condition on ``Board``: true for the boards this member may see."""
    shared_with_me = exists().where(
        BoardShare.board_id == Board.id, BoardShare.member_id == member.id
    )
    return and_(
        Board.household_id == member.household_id,
        or_(
            Board.visibility == HOUSEHOLD,
            Board.owner_id == member.id,
            and_(Board.visibility == SHARED, shared_with_me),
        ),
    )


def visible_boards(db: Session, member: Member) -> list[Board]:
    return list(
        db.scalars(select(Board).where(can_see(member)).order_by(Board.created_at, Board.id))
    )


def get_board(db: Session, member: Member, board_id: str) -> Board:
    """The board, if this member may see it; otherwise a 404."""
    board = db.scalar(select(Board).where(Board.id == board_id, can_see(member)))
    if board is None:
        raise NO_SUCH_BOARD
    return board


def get_card(db: Session, member: Member, card_id: str) -> tuple[Card, Board]:
    """The card and its board, if this member may see the board; otherwise a 404."""
    row = db.execute(
        select(Card, Board)
        .join(Board, Board.id == Card.board_id)
        .where(Card.id == card_id, can_see(member))
    ).first()
    if row is None:
        raise NO_SUCH_CARD
    return row[0], row[1]


def get_item(
    db: Session, member: Member, card_id: str, item_id: str
) -> tuple[ChecklistItem, Card, Board]:
    """A checklist item of a card this member may see; otherwise a 404."""
    card, board = get_card(db, member, card_id)
    item = db.scalar(
        select(ChecklistItem).where(ChecklistItem.id == item_id, ChecklistItem.card_id == card.id)
    )
    if item is None:
        raise Problem(404, "not-found", "No such item.")
    return item, card, board


def audience(db: Session, board: Board) -> set[str]:
    """The ids of everyone who may see this board right now: who may hear its live events."""
    if board.visibility == HOUSEHOLD:
        return set(db.scalars(select(Member.id).where(Member.household_id == board.household_id)))
    people = {board.owner_id}
    if board.visibility == SHARED:
        people |= set(
            db.scalars(select(BoardShare.member_id).where(BoardShare.board_id == board.id))
        )
    return people


def can_manage(board: Board, member: Member) -> bool:
    """Rename, change who sees it, change who it is shared with: the owner only. An adult who is
    not the owner has no such power, as for every other member."""
    return board.owner_id == member.id


def forget_member_on_board(db: Session, board_id: str, member_ids: set[str]) -> None:
    """When people lose sight of a board: drop what ties them to it (their assignments, their hides
    and their view), so nothing of it lingers in their lists or in Today."""
    if not member_ids:
        return
    card_ids = select(Card.id).where(Card.board_id == board_id)
    db.execute(
        delete(CardAssignee).where(
            CardAssignee.card_id.in_(card_ids), CardAssignee.member_id.in_(member_ids)
        )
    )
    db.execute(
        delete(CardHide).where(CardHide.card_id.in_(card_ids), CardHide.member_id.in_(member_ids))
    )
    db.execute(
        delete(BoardPref).where(BoardPref.board_id == board_id, BoardPref.member_id.in_(member_ids))
    )


def release_boards_of(db: Session, member: Member) -> None:
    """Called when a member is removed, before they are deleted. A private board goes with them. A
    household board is handed to the oldest adult. A shared board is handed to the oldest member it
    is shared with, and becomes private if no one else is left on it. Nothing is ever handed to
    someone who could not already see it."""
    boards = list(db.scalars(select(Board).where(Board.owner_id == member.id)))
    for board in boards:
        if board.visibility == PRIVATE:
            db.delete(board)
            continue
        if board.visibility == HOUSEHOLD:
            heir = db.scalar(
                select(Member.id)
                .where(Member.household_id == member.household_id, Member.role == ADULT)
                .where(Member.id != member.id)
                .order_by(Member.created_at, Member.id)
            )
        else:
            heir = db.scalar(
                select(Member.id)
                .join(BoardShare, BoardShare.member_id == Member.id)
                .where(BoardShare.board_id == board.id, Member.id != member.id)
                .order_by(Member.created_at, Member.id)
            )
        if heir is None:  # a shared board with nobody else on it
            db.delete(board)
            continue
        board.owner_id = heir
        if board.visibility == SHARED:
            db.execute(
                delete(BoardShare).where(
                    BoardShare.board_id == board.id, BoardShare.member_id == heir
                )
            )
            if not db.scalar(select(exists().where(BoardShare.board_id == board.id))):
                board.visibility = PRIVATE
    db.flush()
    db.execute(update(Card).where(Card.created_by == member.id).values(created_by=None))
