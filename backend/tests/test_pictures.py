"""ADR-024: profile pictures. Every image here is drawn by the test; every name is made up."""

import re
import stat
from collections.abc import Callable, Iterator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong import pictures
from erelong.api.pictures import _in_my_household
from erelong.models import Member
from erelong.problems import Problem
from tests.conftest import ALL_FEATURES, Server, add_member, join, my_id, new_client, sign_up

ON = f"{ALL_FEATURES},pictures"
ADDRESS = re.compile(r"/api/v1/members/(?P<id>[0-9A-Z]{26})/picture\?v=(?P<stamp>[0-9a-f]{8})")


@pytest.fixture
def snap(make_server: Callable[..., Server]) -> Server:
    """A household with the pictures switch on: Robin (adult), signed in on ``client``."""
    server = make_server(features=ON)
    response = server.client.post(
        "/api/v1/setup",
        json={
            "code": server.code,
            "household_name": "The Test House",
            "name": "Robin",
            "password": "correct horse battery",
        },
    )
    assert response.status_code == 201, response.text
    return server


def picture_bytes(
    kind: str = "PNG",
    size: tuple[int, int] = (320, 200),
    colour: tuple[int, int, int] = (200, 60, 60),
    **save: object,
) -> bytes:
    out = BytesIO()
    Image.new("RGB", size, colour).save(out, kind, **save)
    return out.getvalue()


def noise(size: tuple[int, int]) -> bytes:
    """A PNG that does not shrink much, so it is a few hundred kilobytes."""
    import os

    out = BytesIO()
    Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3)).save(out, "PNG")
    return out.getvalue()


def put(client: TestClient, member_id: str, data: bytes, kind: str = "image/png"):  # type: ignore[no-untyped-def]
    return client.put(
        f"/api/v1/members/{member_id}/picture", content=data, headers={"Content-Type": kind}
    )


def stored(server: Server, member_id: str) -> Path:
    data_dir: Path = server.app.state.settings.data_dir
    return data_dir / "pictures" / f"{member_id}.webp"


# --- the switch --------------------------------------------------------------------------------


def test_with_the_switch_off_every_picture_route_says_not_found(household: Server) -> None:
    me = my_id(household)
    for response in (
        put(household.client, me, picture_bytes()),
        household.client.get(f"/api/v1/members/{me}/picture"),
        household.client.delete(f"/api/v1/members/{me}/picture"),
    ):
        assert response.status_code == 404
        assert response.json()["type"].endswith("/feature-off")
    assert household.client.get("/api/v1/auth/me").json()["member"]["picture"] is None
    assert household.client.get("/api/v1/members").json()[0]["picture"] is None


def test_switching_it_off_hides_pictures_already_stored(
    make_server: Callable[..., Server], snap: Server
) -> None:
    me = my_id(snap)
    assert put(snap.client, me, picture_bytes()).status_code == 200
    on_now = snap.client.get("/api/v1/members").json()[0]["picture"]
    assert ADDRESS.fullmatch(on_now)
    # The same database and folder, a server with the switch off.
    off = make_server(features=ALL_FEATURES)
    login = off.client.post(
        "/api/v1/auth/login", json={"name": "Robin", "password": "correct horse battery"}
    )
    assert login.status_code == 200
    assert login.json()["member"]["picture"] is None
    assert off.client.get("/api/v1/members").json()[0]["picture"] is None
    assert off.client.get(f"/api/v1/members/{me}/picture").status_code == 404
    assert stored(off, me).is_file()  # hidden, not deleted


# --- upload, look, change ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "header"),
    [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp")],
)
def test_each_of_the_three_types_is_stored_as_a_256_square_webp(
    snap: Server, kind: str, header: str
) -> None:
    me = my_id(snap)
    response = put(snap.client, me, picture_bytes(kind), header)
    assert response.status_code == 200, response.text
    address = response.json()["picture"]
    found = ADDRESS.fullmatch(address)
    assert found
    assert found["id"] == me
    got = snap.client.get(address)
    assert got.status_code == 200
    assert got.headers["content-type"] == "image/webp"
    assert got.headers["cache-control"].startswith("private, max-age=")
    assert got.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in got.headers["content-security-policy"]
    image = Image.open(BytesIO(got.content))
    assert (image.format, image.size) == ("WEBP", (256, 256))
    # The same address is in /auth/me and the member list.
    assert snap.client.get("/api/v1/auth/me").json()["member"]["picture"] == address
    assert snap.client.get("/api/v1/members").json()[0]["picture"] == address


def test_a_wide_picture_is_cut_to_its_middle(snap: Server) -> None:
    wide = Image.new("RGB", (300, 100))
    for x in range(300):
        colour = (255, 0, 0) if x < 100 else (0, 255, 0) if x < 200 else (0, 0, 255)
        for y in range(100):
            wide.putpixel((x, y), colour)
    out = BytesIO()
    wide.save(out, "PNG")
    me = my_id(snap)
    assert put(snap.client, me, out.getvalue()).status_code == 200
    got = Image.open(BytesIO(snap.client.get(f"/api/v1/members/{me}/picture").content)).convert(
        "RGB"
    )
    for corner in ((2, 2), (253, 2), (2, 253), (253, 253), (128, 128)):
        red, green, blue = got.getpixel(corner)  # type: ignore[misc]
        assert green > 200 > max(red, blue) + 100, corner  # the green middle third only


def test_a_phone_photo_turned_by_its_orientation_is_stood_up_first(snap: Server) -> None:
    # Left half red, right half blue, with the "turn me 90 degrees clockwise" mark (6): upright,
    # the red half is the top.
    sideways = Image.new("RGB", (100, 50))
    for x in range(100):
        for y in range(50):
            sideways.putpixel((x, y), (255, 0, 0) if x < 50 else (0, 0, 255))
    exif = Image.Exif()
    exif[0x0112] = 6
    out = BytesIO()
    sideways.save(out, "JPEG", quality=95, exif=exif)
    me = my_id(snap)
    assert put(snap.client, me, out.getvalue(), "image/jpeg").status_code == 200
    got = Image.open(BytesIO(snap.client.get(f"/api/v1/members/{me}/picture").content)).convert(
        "RGB"
    )
    top, bottom = got.getpixel((128, 10)), got.getpixel((128, 245))
    assert top[0] > 200 > top[2]  # type: ignore[index]
    assert bottom[2] > 200 > bottom[0]  # type: ignore[index]


def test_a_picture_with_transparency_keeps_it(snap: Server) -> None:
    out = BytesIO()
    Image.new("RGBA", (64, 64), (10, 120, 40, 0)).save(out, "PNG")
    me = my_id(snap)
    assert put(snap.client, me, out.getvalue()).status_code == 200
    got = Image.open(BytesIO(snap.client.get(f"/api/v1/members/{me}/picture").content))
    assert got.mode == "RGBA"
    assert got.getpixel((100, 100))[3] == 0  # type: ignore[index]


def test_the_camera_data_and_location_are_gone_from_the_stored_file(snap: Server) -> None:
    exif = Image.Exif()
    exif[0x010F] = "MadeUpCamera"  # make
    exif[0x0110] = "Model Q-17"
    exif[0x010E] = "Robin's front door"  # description
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2] = "N", (48.0, 51.0, 29.52)  # latitude
    gps[3], gps[4] = "E", (2.0, 17.0, 40.2)  # longitude
    exif[0x8825] = gps
    original = BytesIO()
    Image.new("RGB", (300, 300), (30, 90, 160)).save(original, "JPEG", exif=exif)
    upload = original.getvalue()
    # The test image really does carry the location, so the check below means something.
    sent = Image.open(BytesIO(upload)).getexif()
    assert sent.get_ifd(0x8825)[1] == "N"
    assert b"MadeUpCamera" in upload
    assert b"Robin's front door" in upload
    # And a colour profile and some notes after the image, which are also not to be kept.
    upload += b"\x00trailing note about the front door\x00"

    me = my_id(snap)
    assert put(snap.client, me, upload, "image/jpeg").status_code == 200
    data = stored(snap, me).read_bytes()
    image = Image.open(BytesIO(data))
    assert len(image.getexif()) == 0
    assert "exif" not in image.info
    assert "icc_profile" not in image.info
    assert "xmp" not in image.info
    # In the file itself: a WebP is a list of chunks, and only the picture's own are in it.
    chunks = {data[i : i + 4] for i in (12,)}
    assert chunks <= {b"VP8 ", b"VP8L", b"VP8X"}
    for marker in (b"EXIF", b"XMP ", b"ICCP", b"MadeUpCamera", b"front door", b"Model Q-17"):
        assert marker not in data
    if chunks == {b"VP8X"}:  # an extended file lists its extras in a flag byte
        assert data[20] & 0b00101100 == 0  # no ICC, EXIF or XMP flags
    # What a download of the picture holds is that same file.
    assert snap.client.get(f"/api/v1/members/{me}/picture").content == data


def test_each_new_picture_has_a_new_stamp_and_a_removed_one_comes_back_with_another(
    snap: Server,
) -> None:
    me = my_id(snap)
    stamps = []
    for _ in range(3):
        stamps.append(put(snap.client, me, picture_bytes()).json()["picture"])
    assert len(set(stamps)) == 3
    assert snap.client.delete(f"/api/v1/members/{me}/picture").status_code == 204
    again = put(snap.client, me, picture_bytes()).json()["picture"]
    assert again not in stamps


def test_a_picture_that_is_refused_leaves_the_old_one_alone(snap: Server) -> None:
    me = my_id(snap)
    first = put(snap.client, me, picture_bytes("PNG", colour=(0, 0, 200))).json()["picture"]
    before = stored(snap, me).read_bytes()
    assert put(snap.client, me, b"\x89PNG\r\n\x1a\nnot really").status_code == 415
    assert stored(snap, me).read_bytes() == before
    assert snap.client.get("/api/v1/members").json()[0]["picture"] == first


# --- what is refused ---------------------------------------------------------------------------


def test_what_is_not_one_of_the_three_pictures_is_refused(snap: Server) -> None:
    me = my_id(snap)
    gif = BytesIO()
    Image.new("RGB", (10, 10)).save(gif, "GIF")
    bmp = BytesIO()
    Image.new("RGB", (10, 10)).save(bmp, "BMP")
    png = picture_bytes("PNG")
    cases = [
        (b"just some words", "image/png"),
        (b"", "image/png"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "image/jpeg"),
        (gif.getvalue(), "image/png"),  # the header says png; the bytes say gif
        (bmp.getvalue(), "image/jpeg"),
        (png, "image/gif"),  # real, but the header names a type that is not allowed
        (png, "application/octet-stream"),
        (png, "text/plain"),
        (png[:100], "image/png"),  # cut off
        (b"RIFF\x00\x00\x00\x00WEBPjunk", "image/webp"),
        (b"\xff\xd8\xff\xe0 and then nothing sensible", "image/jpeg"),
    ]
    for data, kind in cases:
        response = put(snap.client, me, data, kind)
        assert response.status_code == 415, (kind, data[:20], response.text)
        assert response.json()["type"].endswith("/not-a-picture")
    assert not stored(snap, me).exists()
    assert snap.client.get("/api/v1/members").json()[0]["picture"] is None


def test_the_bytes_decide_not_the_header(snap: Server) -> None:
    me = my_id(snap)
    # A real PNG sent under the JPEG header is a real picture, and is stored as one.
    assert put(snap.client, me, picture_bytes("PNG"), "image/jpeg").status_code == 200


def test_more_than_a_mebibyte_is_refused_by_its_stated_length(snap: Server) -> None:
    me = my_id(snap)
    big = picture_bytes("PNG") + b"\x00" * pictures.MAX_BYTES
    response = put(snap.client, me, big)
    assert response.status_code == 413
    assert response.json()["type"].endswith("/too-large")
    assert not stored(snap, me).exists()


def test_more_than_a_mebibyte_with_no_stated_length_is_cut_off_too(snap: Server) -> None:
    me = my_id(snap)

    def chunks() -> Iterator[bytes]:
        yield picture_bytes("PNG")
        for _ in range(400):
            yield b"\x00" * 4096

    response = snap.client.put(
        f"/api/v1/members/{me}/picture", content=chunks(), headers={"Content-Type": "image/png"}
    )
    assert response.status_code == 413
    assert not stored(snap, me).exists()


def test_a_lie_about_the_length_does_not_get_more_through(snap: Server) -> None:
    me = my_id(snap)
    big = picture_bytes("PNG") + b"\x00" * pictures.MAX_BYTES
    response = snap.client.put(
        f"/api/v1/members/{me}/picture",
        content=big,
        headers={"Content-Type": "image/png", "Content-Length": "500"},
    )
    assert response.status_code != 200
    assert not stored(snap, me).exists()


def test_exactly_a_mebibyte_is_allowed_and_one_byte_more_is_not(snap: Server) -> None:
    me = my_id(snap)
    base = picture_bytes("PNG")
    padded = base + b"\x00" * (pictures.MAX_BYTES - len(base))
    assert len(padded) == pictures.MAX_BYTES
    assert put(snap.client, me, padded).status_code == 200
    assert put(snap.client, me, padded + b"\x00").status_code == 413


def test_a_picture_far_bigger_than_the_web_form_limit_still_goes_through(snap: Server) -> None:
    # Everything else is held to 64 KiB; the picture route alone takes more.
    me = my_id(snap)
    data = noise((300, 300))
    assert 64 * 1024 < len(data) < pictures.MAX_BYTES
    assert put(snap.client, me, data).status_code == 200


def test_the_larger_limit_belongs_to_the_picture_route_alone(snap: Server) -> None:
    big = '{"name": "Robin", "password": "' + "x" * 200_000 + '"}'
    response = new_client(snap).post(
        "/api/v1/auth/login", content=big, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
    # A GET or a POST to the same path does not get it either.
    me = my_id(snap)
    response = snap.client.post(
        f"/api/v1/members/{me}/picture",
        content=b"\x00" * 100_000,
        headers={"Content-Type": "image/png"},
    )
    assert response.status_code == 413


def test_a_picture_with_too_many_pixels_is_refused_before_it_is_drawn(snap: Server) -> None:
    me = my_id(snap)
    flat = BytesIO()
    Image.new("L", (5000, 5000), 7).save(flat, "PNG")  # 25 million pixels, a few kilobytes
    assert len(flat.getvalue()) < pictures.MAX_BYTES
    response = put(snap.client, me, flat.getvalue())
    assert response.status_code == 413
    assert response.json()["type"].endswith("/picture-too-large")
    # Past Pillow's own limit for a decompression bomb.
    huge = BytesIO()
    Image.new("1", (20000, 20000), 1).save(huge, "PNG")
    assert len(huge.getvalue()) < pictures.MAX_BYTES
    response = put(snap.client, me, huge.getvalue())
    assert response.status_code == 413
    assert response.json()["type"].endswith("/picture-too-large")
    assert not stored(snap, me).exists()


def test_a_picture_just_under_the_pixel_limit_is_allowed(snap: Server) -> None:
    me = my_id(snap)
    flat = BytesIO()
    Image.new("L", (4000, 4000), 7).save(flat, "PNG")  # exactly 16 million
    assert put(snap.client, me, flat.getvalue()).status_code == 200


# --- who may do what ---------------------------------------------------------------------------


def test_only_you_change_your_own_picture_even_an_adult_not_another_persons(snap: Server) -> None:
    quinn_id, quinn = sign_up(snap, "Quinn")
    robin = my_id(snap)
    assert put(quinn, quinn_id, picture_bytes()).status_code == 200
    for response in (
        put(snap.client, quinn_id, picture_bytes()),  # an adult, for a member
        put(quinn, robin, picture_bytes()),  # a member, for an adult
        snap.client.delete(f"/api/v1/members/{quinn_id}/picture"),
        quinn.delete(f"/api/v1/members/{robin}/picture"),
    ):
        assert response.status_code == 403
        assert response.json()["type"].endswith("/not-your-picture")
    assert stored(snap, quinn_id).is_file()
    assert not stored(snap, robin).exists()


def test_anyone_signed_in_to_the_household_can_see_a_picture_and_no_one_else(
    snap: Server,
) -> None:
    quinn_id, quinn = sign_up(snap, "Quinn")
    assert put(snap.client, my_id(snap), picture_bytes()).status_code == 200
    robin = my_id(snap)
    seen = quinn.get(f"/api/v1/members/{robin}/picture")
    assert seen.status_code == 200
    assert seen.content == stored(snap, robin).read_bytes()
    # Not signed in: never.
    stranger = new_client(snap)
    for address in (f"/api/v1/members/{robin}/picture", f"/api/v1/members/{robin}/picture?v=abc"):
        response = stranger.get(address)
        assert response.status_code == 401
        assert response.headers["content-type"].startswith("application/problem+json")
    assert put(stranger, robin, picture_bytes()).status_code == 401
    assert stranger.delete(f"/api/v1/members/{robin}/picture").status_code == 401
    del quinn_id


def test_no_picture_and_no_such_member_are_both_not_found(snap: Server) -> None:
    quinn_id, _ = sign_up(snap, "Quinn")
    assert snap.client.get(f"/api/v1/members/{quinn_id}/picture").status_code == 404
    assert snap.client.get("/api/v1/members/01AAAAAAAAAAAAAAAAAAAAAAAA/picture").status_code == 404
    assert put(snap.client, "01AAAAAAAAAAAAAAAAAAAAAAAA", picture_bytes()).status_code == 404
    # Made-up ids that try to leave the folder never reach the disk.
    for odd in ("..%2F..%2Ferelong.db", "%2e%2e", "a%00b"):
        assert snap.client.get(f"/api/v1/members/{odd}/picture").status_code in (404, 422)


def test_a_member_of_another_household_is_not_found(snap: Server) -> None:
    # The schema allows one household per installation, so a second cannot be stored; the check
    # that would keep it apart is tried on its own.
    robin = my_id(snap)
    with Session(snap.app.state.engine) as db:
        stranger = Member(household_id="OTHER", name="Pat", name_key="pat", role="adult")
        with pytest.raises(Problem) as caught:
            _in_my_household(db, stranger, robin)
        assert caught.value.status == 404


def test_removing_your_picture_takes_the_file_and_the_address_away(snap: Server) -> None:
    me = my_id(snap)
    assert put(snap.client, me, picture_bytes()).status_code == 200
    assert snap.client.delete(f"/api/v1/members/{me}/picture").status_code == 204
    assert not stored(snap, me).exists()
    assert snap.client.get(f"/api/v1/members/{me}/picture").status_code == 404
    assert snap.client.get("/api/v1/auth/me").json()["member"]["picture"] is None
    assert snap.client.delete(f"/api/v1/members/{me}/picture").status_code == 204  # nothing to do


def test_removing_a_member_removes_their_picture_file(snap: Server) -> None:
    quinn_id, quinn = sign_up(snap, "Quinn")
    assert put(quinn, quinn_id, picture_bytes()).status_code == 200
    assert stored(snap, quinn_id).is_file()
    assert snap.client.delete(f"/api/v1/members/{quinn_id}").status_code == 204
    assert not stored(snap, quinn_id).exists()
    assert list(stored(snap, quinn_id).parent.iterdir()) == []


# --- on disk -----------------------------------------------------------------------------------


def test_the_files_are_private_named_by_id_and_nothing_else_is_left_beside_them(
    snap: Server,
) -> None:
    quinn_id, quinn = sign_up(snap, "Quinn")
    me = my_id(snap)
    assert put(snap.client, me, picture_bytes()).status_code == 200
    assert put(quinn, quinn_id, picture_bytes("JPEG")).status_code == 200
    assert put(quinn, quinn_id, picture_bytes("JPEG", colour=(1, 2, 3))).status_code == 200
    folder = stored(snap, me).parent
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert sorted(path.name for path in folder.iterdir()) == sorted(
        [f"{me}.webp", f"{quinn_id}.webp"]
    )
    for path in folder.iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_database_keeps_only_a_stamp_not_the_picture(snap: Server) -> None:
    me = my_id(snap)
    put(snap.client, me, picture_bytes())
    with Session(snap.app.state.engine) as db:
        member = db.scalars(select(Member).where(Member.id == me)).one()
        assert re.fullmatch(r"[0-9a-f]{8}", member.picture_stamp or "")


def test_a_member_made_while_the_switch_is_on_starts_with_no_picture(snap: Server) -> None:
    member, code = add_member(snap, "Sam")
    assert member["picture"] is None
    assert join(snap, code).get("/api/v1/auth/me").json()["member"]["picture"] is None


def test_an_upload_in_flight_when_the_member_is_removed_leaves_no_file_behind(
    snap: Server, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review R-P1 (stage 4): a removal that lands while the picture is being redrawn."""
    quinn_id, quinn = sign_up(snap, "Quinn")
    real = pictures.redraw

    def redraw_while_an_adult_removes_quinn(data: bytes) -> bytes:
        out = real(data)
        assert snap.client.delete(f"/api/v1/members/{quinn_id}").status_code == 204
        return out

    monkeypatch.setattr(pictures, "redraw", redraw_while_an_adult_removes_quinn)
    response = put(quinn, quinn_id, picture_bytes())
    assert response.status_code == 404
    assert not stored(snap, quinn_id).exists()
