import unicodedata
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erelong.models import ChecklistItem

MAX_ITEMS = 200  # per card


def _no_control_characters(value: str) -> str:
    if any(unicodedata.category(ch) == "Cc" for ch in value):
        raise ValueError("no control characters")
    return value


# Trimmed first, then held to 1..200 characters.
ItemText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_no_control_characters),
]


class ChecklistItemOut(BaseModel):
    id: str
    card_id: str
    text: str
    checked: bool
    checked_at: datetime | None
    position: int

    @classmethod
    def of(cls, item: ChecklistItem) -> ChecklistItemOut:
        return cls(
            id=item.id,
            card_id=item.card_id,
            text=item.text,
            checked=item.checked,
            checked_at=item.checked_at,
            position=item.position,
        )


class ChecklistItemIn(BaseModel):
    text: ItemText
    # Where to put it; left out, it goes at the end. Past the end counts as the end.
    position: Annotated[int, Field(ge=0)] | None = None


class ChecklistItemPatch(BaseModel):
    text: ItemText | None = None
    position: Annotated[int, Field(ge=0)] | None = None


class CheckedIn(BaseModel):
    """The state to set, never 'flip it': sending it twice does no harm (ADR-019)."""

    checked: bool
