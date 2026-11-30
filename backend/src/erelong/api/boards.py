"""Boards, who sees them, their columns, and each member's own settings for a board (M1).

Every route finds its board through ``access.get_board``, so a board the member may not see answers
404 exactly as one that does not exist. Sharing changes are the one place a board can be taken from
someone: the people who lose sight of it are worked out before anything changes, and everything
that tied them to the board goes in the same transaction.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from erelong import access, announce
from erelong.api.board_schemas import (
    BoardDetailOut,
    BoardIn,
    BoardOut,
    BoardPatch,
    ColumnIn,
    ColumnOut,
    ColumnPatch,
    HiddenIn,
    PersonOut,
    ViewIn,
)
from erelong.auth import CurrentMember, Db
from erelong.features import require_feature
from erelong.models import (
    HOUSEHOLD,
    KANBAN,
    SHARED,
    Board,
    BoardColumn,
    BoardPref,
    BoardShare,
    Card,
    Member,
)
from erelong.problems import Problem

router = APIRouter(
    prefix="/api/v1", tags=["boards"], dependencies=[Depends(require_feature("boards"))]
)

COLUMNS_AT_FIRST = ("To do", "Doing", "Done")


def _sentence(names: list[str]) -> str:
    """'Quinn', 'Quinn and Pat', 'Quinn, Pat and Sam'."""
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def _present(db: Session, member: Member, boards: list[Board]) -> list[BoardOut]:
    """The boards as this member is told of them: their own view and hide, and who can see each."""
    names = dict(
        db.execute(
            select(Member.id, Member.name).where(Member.household_id == member.household_id)
        ).all()
    )
    prefs = {
        pref.board_id: pref
        for pref in db.scalars(
            select(BoardPref).where(
                BoardPref.member_id == member.id, BoardPref.board_id.in_([b.id for b in boards])
            )
        )
    }
    out: list[BoardOut] = []
    for board in boards:
        # The owner first, then everyone else by name.
        seers = access.audience(db, board) & names.keys()
        rest = sorted(seers - {board.owner_id}, key=lambda i: (names[i].casefold(), names[i]))
        sees = [PersonOut(id=i, name=names[i]) for i in [board.owner_id, *rest]]
        # Told from the caller's side: the owner counts as one of the others to a sharee.
        others = [person.name for person in sees if person.id != member.id]
        if board.visibility == HOUSEHOLD:
            label = "Everyone"
        elif board.visibility == SHARED and others:
            label = "Shared with " + _sentence(others)
        else:
            label = "Only me"
        pref = prefs.get(board.id)
        out.append(
            BoardOut(
                id=board.id,
                name=board.name,
                kind=board.kind,
                visibility=board.visibility,
                owner_id=board.owner_id,
                mine=board.owner_id == member.id,
                view=pref.view
                if pref and pref.view
                else ("cards" if board.kind == KANBAN else "checklist"),
                hidden=bool(pref and pref.hidden),
                created_at=board.created_at,
                sees=sees,
                label=label,
            )
        )
    return out


def _columns(db: Session, board_id: str) -> list[BoardColumn]:
    return list(
        db.scalars(
            select(BoardColumn)
            .where(BoardColumn.board_id == board_id)
            .order_by(BoardColumn.position, BoardColumn.id)
        )
    )


def _detail(db: Session, member: Member, board: Board) -> BoardDetailOut:
    (out,) = _present(db, member, [board])
    columns = [ColumnOut.model_validate(c, from_attributes=True) for c in _columns(db, board.id)]
    return BoardDetailOut(**out.model_dump(), columns=columns)


def _bad_sharing(title: str) -> Problem:
    return Problem(422, "bad-sharing", title)


def _check_sharees(db: Session, owner_id: str, household_id: str, ids: list[str]) -> set[str]:
    """The people a board is to be shared with: members of this household, not its owner."""
    wanted = set(ids)
    if not wanted:
        raise _bad_sharing("Choose at least one person to share the board with.")
    if owner_id in wanted:
        raise _bad_sharing("A board is always seen by its owner; leave them off the list.")
    known = set(
        db.scalars(
            select(Member.id).where(Member.household_id == household_id, Member.id.in_(wanted))
        )
    )
    if known != wanted:
        raise _bad_sharing("Everyone a board is shared with must be a member of the household.")
    return wanted


def _own_board(db: Session, member: Member, board_id: str) -> Board:
    board = access.get_board(db, member, board_id)
    if not access.can_manage(board, member):
        raise Problem(403, "owner-only", "Only the person who owns a board can change that.")
    return board


def _column(db: Session, board: Board, column_id: str) -> BoardColumn:
    column = db.scalar(
        select(BoardColumn).where(BoardColumn.id == column_id, BoardColumn.board_id == board.id)
    )
    if column is None:
        raise Problem(404, "not-found", "No such column.")
    return column


def _resequence(columns: list[BoardColumn]) -> None:
    for index, column in enumerate(columns):
        column.position = index


@router.get("/boards")
def list_boards(member: CurrentMember, db: Db, include_hidden: bool = False) -> list[BoardOut]:
    boards = _present(db, member, access.visible_boards(db, member))
    return boards if include_hidden else [board for board in boards if not board.hidden]


@router.post("/boards", status_code=201)
def create_board(body: BoardIn, request: Request, member: CurrentMember, db: Db) -> BoardDetailOut:
    if body.visibility == SHARED:
        sharees = _check_sharees(db, member.id, member.household_id, body.shared_with)
    elif body.shared_with:
        raise _bad_sharing("Only a shared board has a list of people it is shared with.")
    else:
        sharees = set()
    board = Board(
        household_id=member.household_id,
        owner_id=member.id,
        name=body.name,
        kind=body.kind,
        visibility=body.visibility,
    )
    db.add(board)
    db.flush()
    for index, name in enumerate(COLUMNS_AT_FIRST):
        db.add(
            BoardColumn(
                board_id=board.id,
                name=name,
                position=index,
                is_done=index == len(COLUMNS_AT_FIRST) - 1,
            )
        )
    db.add_all(BoardShare(board_id=board.id, member_id=person) for person in sharees)
    db.commit()
    announce.board_event(request, db, board, "board.created")
    return _detail(db, member, board)


@router.get("/boards/{board_id}")
def get_board(board_id: str, member: CurrentMember, db: Db) -> BoardDetailOut:
    return _detail(db, member, access.get_board(db, member, board_id))


@router.patch("/boards/{board_id}")
def update_board(
    board_id: str, body: BoardPatch, request: Request, member: CurrentMember, db: Db
) -> BoardOut:
    board = _own_board(db, member, board_id)
    visibility = body.visibility or board.visibility

    # Work out what the share list becomes: None leaves it as it is.
    sharees: set[str] | None
    if visibility == SHARED:
        if body.shared_with is None:
            if board.visibility != SHARED:
                raise _bad_sharing("Choose at least one person to share the board with.")
            sharees = None
        else:
            sharees = _check_sharees(db, member.id, member.household_id, body.shared_with)
    elif body.shared_with:
        raise _bad_sharing("Only a shared board has a list of people it is shared with.")
    else:
        sharees = set()

    before = access.audience(db, board)  # before anything changes
    if body.name is not None:
        board.name = body.name
    if body.kind is not None:
        board.kind = body.kind
    board.visibility = visibility
    if sharees is not None:
        current = set(
            db.scalars(select(BoardShare.member_id).where(BoardShare.board_id == board.id))
        )
        if current - sharees:
            db.execute(
                delete(BoardShare).where(
                    BoardShare.board_id == board.id, BoardShare.member_id.in_(current - sharees)
                )
            )
        db.add_all(BoardShare(board_id=board.id, member_id=person) for person in sharees - current)
    db.flush()
    lost = before - access.audience(db, board)
    access.forget_member_on_board(db, board.id, lost)
    db.commit()

    if lost:
        announce.to_members(request, lost, "board.removed", board_id=board.id)
    announce.board_event(request, db, board, "board.updated")
    return _present(db, member, [board])[0]


def _own_pref(db: Session, board: Board, member: Member) -> BoardPref:
    pref = db.get(BoardPref, (board.id, member.id))
    if pref is None:
        pref = BoardPref(board_id=board.id, member_id=member.id, hidden=False)
        db.add(pref)
    return pref


def _save_pref(db: Session, board: Board, member: Member, **fields: object) -> None:
    """Sets this member's own choices for a board. Two devices doing it at once both succeed: the
    one that finds the row made meanwhile sets it too."""
    for _ in range(2):
        pref = _own_pref(db, board, member)
        for name, value in fields.items():
            setattr(pref, name, value)
        try:
            db.commit()
            return
        except IntegrityError:
            db.rollback()
    raise Problem(409, "try-again", "That did not save; please try again.")


@router.put("/boards/{board_id}/hidden")
def hide_board(
    board_id: str, body: HiddenIn, request: Request, member: CurrentMember, db: Db
) -> BoardOut:
    board = access.get_board(db, member, board_id)
    _save_pref(db, board, member, hidden=body.hidden)
    announce.to_members(request, {member.id}, "board.pref", board_id=board.id)
    return _present(db, member, [board])[0]


@router.put("/boards/{board_id}/view")
def choose_view(
    board_id: str, body: ViewIn, request: Request, member: CurrentMember, db: Db
) -> BoardOut:
    board = access.get_board(db, member, board_id)
    _save_pref(db, board, member, view=body.view)
    announce.to_members(request, {member.id}, "board.pref", board_id=board.id)
    return _present(db, member, [board])[0]


@router.post("/boards/{board_id}/columns", status_code=201)
def add_column(
    board_id: str, body: ColumnIn, request: Request, member: CurrentMember, db: Db
) -> ColumnOut:
    board = access.get_board(db, member, board_id)
    existing = _columns(db, board.id)
    if body.is_done and any(c.is_done for c in existing):
        raise Problem(409, "done-column-exists", "This board already has a done column.")
    column = BoardColumn(
        board_id=board.id, name=body.name, position=len(existing), is_done=body.is_done
    )
    db.add(column)
    try:
        db.commit()
    except IntegrityError as exc:  # another request made the done column first
        db.rollback()
        raise Problem(409, "done-column-exists", "This board already has a done column.") from exc
    announce.board_event(request, db, board, "column.created", column_id=column.id)
    return ColumnOut.model_validate(column, from_attributes=True)


@router.patch("/boards/{board_id}/columns/{column_id}")
def update_column(
    board_id: str,
    column_id: str,
    body: ColumnPatch,
    request: Request,
    member: CurrentMember,
    db: Db,
) -> ColumnOut:
    board = access.get_board(db, member, board_id)
    column = _column(db, board, column_id)
    if body.name is not None:
        column.name = body.name
    if body.position is not None:
        columns = [c for c in _columns(db, board.id) if c.id != column.id]
        columns.insert(max(0, min(body.position, len(columns))), column)
        _resequence(columns)
    db.commit()
    announce.board_event(request, db, board, "column.updated", column_id=column.id)
    return ColumnOut.model_validate(column, from_attributes=True)


@router.delete("/boards/{board_id}/columns/{column_id}", status_code=204)
def delete_column(
    board_id: str, column_id: str, request: Request, member: CurrentMember, db: Db
) -> None:
    board = access.get_board(db, member, board_id)
    column = _column(db, board, column_id)
    if db.scalar(select(func.count()).select_from(Card).where(Card.column_id == column.id)):
        raise Problem(409, "column-not-empty", "Move or finish the cards in this column first.")
    db.delete(column)
    db.flush()
    _resequence(_columns(db, board.id))
    db.commit()
    announce.board_event(request, db, board, "column.deleted", column_id=column_id)
