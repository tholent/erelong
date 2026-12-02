"""Profile pictures (ADR-024): checked, redrawn and kept as files in the data folder.

What a person uploads is never stored. It is checked by what the file really is (its first bytes,
not its name or header), opened by Pillow, turned the right way up, cut to a centred square, drawn
again at 256 by 256 and saved as a new WebP. Saving a new image is what drops everything else the
file carried: photo metadata (such as where a phone took it), colour profiles and any trailing data.
The files are named by the member's id, never by anything the person typed, and sit in a folder only
erelong's own user can read.
"""

import contextlib
import os
from io import BytesIO
from pathlib import Path
from secrets import token_hex

from PIL import Image, ImageOps, UnidentifiedImageError

from erelong.config import Settings
from erelong.problems import Problem

# The largest upload, in bytes. The security middleware allows exactly this much for the one
# picture route (everything else is held to a few kilobytes).
MAX_BYTES = 1024 * 1024
# A picture with more pixels than this is refused before it is decoded (a small file can unpack to
# a huge image). 16 million is a 4000 by 4000 photo.
MAX_PIXELS = 16_000_000
SIZE = 256
CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
# The only formats Pillow is allowed to try.
FORMATS = ["JPEG", "PNG", "WEBP"]
SERVED_TYPE = "image/webp"
FOLDER_MODE = 0o700
FILE_MODE = 0o600
FOLDER = "pictures"
SUFFIX = ".webp"


def sniff(data: bytes) -> str | None:
    """The type the bytes really are, if it is one of the three allowed; otherwise None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def not_a_picture() -> Problem:
    return Problem(
        415,
        "not-a-picture",
        "That is not a picture erelong can use.",
        "Choose a JPEG, PNG or WebP picture.",
    )


def too_big_in_bytes() -> Problem:
    return Problem(413, "too-large", "That picture is too big.", "Choose one under 1 MB.")


def too_big_in_pixels() -> Problem:
    return Problem(
        413,
        "picture-too-large",
        "That picture is too big.",
        "Choose a smaller one, or make it smaller first.",
    )


def redraw(data: bytes) -> bytes:
    """The upload as a new 256 by 256 WebP, or a Problem in plain words."""
    if len(data) > MAX_BYTES:
        raise too_big_in_bytes()
    if sniff(data) is None:
        raise not_a_picture()
    try:
        with Image.open(BytesIO(data), formats=FORMATS) as opened:
            if opened.width * opened.height > MAX_PIXELS:
                raise too_big_in_pixels()
            if opened.format == "JPEG":
                # Lets the decoder shrink as it reads, so a big photo costs little memory.
                opened.draft("RGB", (SIZE * 2, SIZE * 2))
            upright = ImageOps.exif_transpose(opened)  # the phone's rotation, before it is dropped
            has_alpha = upright.mode in ("RGBA", "LA", "PA") or "transparency" in upright.info
            flat = upright.convert("RGBA" if has_alpha else "RGB")
            square = ImageOps.fit(flat, (SIZE, SIZE), method=Image.Resampling.LANCZOS)
            clean = Image.new(square.mode, square.size)
            clean.paste(square)  # a new image: nothing but pixels comes across
            out = BytesIO()
            clean.save(out, "WEBP", quality=85, method=4)
            return out.getvalue()
    except Problem:
        raise
    except Image.DecompressionBombError:
        raise too_big_in_pixels() from None
    except UnidentifiedImageError:
        raise not_a_picture() from None
    except OSError, SyntaxError, ValueError, EOFError, MemoryError:
        # A damaged, cut-off or unsupported file.
        raise not_a_picture() from None


def folder(settings: Settings) -> Path:
    return settings.data_dir / FOLDER


def path_of(settings: Settings, member_id: str) -> Path:
    """Where a member's picture is. The id is erelong's own (a ULID from the database), never text
    from the request: callers pass ``member.id`` after reading the member."""
    return folder(settings) / f"{member_id}{SUFFIX}"


def new_stamp(old: str | None) -> str:
    """A fresh random stamp for the picture's address, so a change shows at once; never the old one.
    It is random, not a time, so it does not tell when someone changed their picture (P2)."""
    while True:
        stamp = token_hex(4)
        if stamp != old:
            return stamp


def save(settings: Settings, member_id: str, webp: bytes) -> None:
    """Writes the picture, private from its first byte, and swaps it in whole."""
    where = folder(settings)
    where.mkdir(mode=FOLDER_MODE, parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        where.chmod(FOLDER_MODE)  # a folder put back from a backup is made private again
    target = path_of(settings, member_id)
    temp = where / f".{member_id}.{token_hex(6)}.tmp"
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(webp)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def read(settings: Settings, member_id: str) -> bytes | None:
    try:
        return path_of(settings, member_id).read_bytes()
    except FileNotFoundError:
        return None


def delete(settings: Settings, member_id: str) -> None:
    path_of(settings, member_id).unlink(missing_ok=True)
