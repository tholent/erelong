"""Profile pictures (ADR-024), behind the "pictures" switch.

A person changes only their own picture. Anyone signed in to the same household may look at it, by
a signed-in request only: the address is not a public one.
"""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError
from starlette.concurrency import run_in_threadpool

from erelong import pictures
from erelong.api.schemas import MemberOut
from erelong.auth import CurrentMember, Db
from erelong.config import Settings
from erelong.features import require_feature
from erelong.models import Member
from erelong.problems import Problem

router = APIRouter(
    prefix="/api/v1/members",
    tags=["pictures"],
    dependencies=[Depends(require_feature("pictures"))],
)

# A day: the address carries a stamp that changes with the picture, so this is never stale.
CACHE = "private, max-age=86400"
# A picture is shown only as an image; nothing in it may run or load anything.
LOCKED_DOWN = {"Content-Security-Policy": "default-src 'none'; sandbox"}

PUT_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            kind: {"schema": {"type": "string", "format": "binary"}}
            for kind in pictures.CONTENT_TYPES
        },
    }
}


def _in_my_household(db: Session, me: Member, member_id: str) -> Member:
    member = db.get(Member, member_id)
    if member is None or member.household_id != me.household_id:
        raise Problem(404, "not-found", "No such member.")
    return member


def _only_you(me: Member, member: Member) -> None:
    if member.id != me.id:
        raise Problem(
            403,
            "not-your-picture",
            "Only you can change your picture.",
            "A picture is its owner's.",
        )


async def _body(request: Request) -> bytes:
    """The upload, read in pieces and cut off at the limit, whatever the headers claim."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > pictures.MAX_BYTES:
        raise pictures.too_big_in_bytes()
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > pictures.MAX_BYTES:
            raise pictures.too_big_in_bytes()
        chunks.append(chunk)
    return b"".join(chunks)


def _store(
    db: Session, settings: Settings, member: Member, data: bytes, pictures_on: bool
) -> MemberOut:
    member_id = member.id  # read now: after a rollback the row may be gone
    webp = pictures.redraw(data)
    pictures.save(settings, member_id, webp)
    member.picture_stamp = pictures.new_stamp(member.picture_stamp)
    try:
        db.commit()
    except StaleDataError:
        # The member was removed while this upload was in flight: their file must not stay behind.
        db.rollback()
        pictures.delete(settings, member_id)
        raise Problem(404, "not-found", "No such member.") from None
    return MemberOut.of(member, pictures=pictures_on)


@router.put("/{member_id}/picture", openapi_extra=PUT_BODY)
async def put_picture(member_id: str, request: Request, me: CurrentMember, db: Db) -> MemberOut:
    """Sets your picture from the raw bytes of a JPEG, PNG or WebP image, at most 1 MiB. It is
    checked, cut to a centred square and saved again at 256 by 256, which drops the camera's
    extra data (such as where it was taken)."""
    member = _in_my_household(db, me, member_id)
    _only_you(me, member)
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind not in pictures.CONTENT_TYPES:
        raise pictures.not_a_picture()
    data = await _body(request)
    settings: Settings = request.app.state.settings
    return await run_in_threadpool(_store, db, settings, member, data, True)


@router.delete("/{member_id}/picture", status_code=204)
def delete_picture(member_id: str, request: Request, me: CurrentMember, db: Db) -> None:
    """Takes your picture away; the initial and colour show again."""
    member = _in_my_household(db, me, member_id)
    _only_you(me, member)
    member.picture_stamp = None
    db.commit()
    pictures.delete(request.app.state.settings, member.id)


@router.get(
    "/{member_id}/picture",
    response_class=Response,
    responses={200: {"content": {pictures.SERVED_TYPE: {}}}},
)
def get_picture(member_id: str, request: Request, me: CurrentMember, db: Db) -> Response:
    member = _in_my_household(db, me, member_id)
    data = pictures.read(request.app.state.settings, member.id) if member.picture_stamp else None
    if data is None:
        raise Problem(404, "no-picture", "No picture.")
    return Response(
        data,
        media_type=pictures.SERVED_TYPE,
        headers={"Cache-Control": CACHE, **LOCKED_DOWN},
    )
