"""The rule for who sees a board (access.py), tried on boards put straight into the database."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong import access
from erelong.models import Board, BoardShare, Member
from erelong.problems import Problem
from tests.conftest import Server, my_id, seed_board, sign_up


def _member(server: Server, member_id: str) -> Member:
    with Session(server.app.state.engine) as db:
        return db.get_one(Member, member_id)


def _sees(server: Server, member_id: str, board_id: str) -> bool:
    with Session(server.app.state.engine) as db:
        member = db.get_one(Member, member_id)
        try:
            access.get_board(db, member, board_id)
        except Problem as problem:
            assert problem.status == 404
            return False
        return True


def test_each_visibility_is_seen_by_exactly_the_right_people(family: Server) -> None:
    robin = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    sam, _ = sign_up(family, "Sam", "adult")
    pat, _ = sign_up(family, "Pat")
    everyone = seed_board(family, quinn, visibility="household")
    private = seed_board(family, quinn, visibility="private")
    shared = seed_board(
        family,
        quinn,
        visibility="shared",
        shared_with=(pat,),
    )
    seen = {
        name: {b for b in (everyone, private, shared) if _sees(family, who, b)}
        for name, who in (
            ("quinn", quinn),
            ("robin", robin),
            ("sam", sam),
            ("pat", pat),
        )
    }
    assert seen["quinn"] == {everyone, private, shared}
    assert seen["pat"] == {everyone, shared}
    # An adult sees no more than anyone else: not another member's private or shared board.
    assert seen["robin"] == {everyone}
    assert seen["sam"] == {everyone}


def test_the_audience_is_the_same_people(family: Server) -> None:
    quinn, _ = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    sam, _ = sign_up(family, "Sam")
    shared = seed_board(
        family,
        quinn,
        visibility="shared",
        shared_with=(pat,),
    )
    private = seed_board(family, quinn, visibility="private")
    with Session(family.app.state.engine) as db:
        assert access.audience(db, db.get_one(Board, shared)) == {quinn, pat}
        assert access.audience(db, db.get_one(Board, private)) == {quinn}
        assert sam not in access.audience(db, db.get_one(Board, shared))


def test_removing_a_member_deletes_their_private_boards_and_hands_on_the_rest(
    family: Server,
) -> None:
    robin = my_id(family)
    quinn, _ = sign_up(family, "Quinn")
    pat, _ = sign_up(family, "Pat")
    sam, _ = sign_up(family, "Sam")
    private = seed_board(family, quinn, visibility="private")
    household = seed_board(family, quinn, visibility="household")
    shared = seed_board(
        family,
        quinn,
        visibility="shared",
        shared_with=(pat, sam),
    )
    alone = seed_board(
        family,
        quinn,
        visibility="shared",
        shared_with=(pat,),
    )
    with Session(family.app.state.engine) as db:  # Pat's board is shared with Sam alone after Pat
        db.add(BoardShare(board_id=alone, member_id=sam))
        db.commit()

    assert family.client.delete(f"/api/v1/members/{quinn}").status_code == 204

    with Session(family.app.state.engine) as db:
        boards = {b.id: b for b in db.scalars(select(Board))}
        assert private not in boards  # nobody else could ever see it
        assert boards[household].owner_id == robin  # the oldest adult
        # Handed to the person it was shared with who has been here longest, not to an adult who
        # could not see it, and still shared with the other.
        assert boards[shared].owner_id == pat
        assert boards[shared].visibility == "shared"
        assert set(
            db.scalars(select(BoardShare.member_id).where(BoardShare.board_id == shared))
        ) == {sam}
        assert boards[alone].owner_id == pat
    assert not _sees(family, robin, shared)  # Robin is an adult and still cannot see it
