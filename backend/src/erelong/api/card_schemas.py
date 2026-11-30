"""The shapes of card requests and answers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, model_validator

from erelong.api.checklist_schemas import ChecklistItemOut
from erelong.models import Card


def _plain(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("needs at least one visible character")
    return value


Title = Annotated[str, Field(max_length=200), AfterValidator(_plain)]
Description = Annotated[str, Field(max_length=10000)]
Label = Annotated[str, Field(max_length=40), AfterValidator(_plain)]
Labels = Annotated[list[Label], Field(max_length=20)]
ItemText = Annotated[str, Field(max_length=200), AfterValidator(_plain)]
AssigneeIds = Annotated[list[str], Field(max_length=100)]
CardType = Literal["task", "trip"]


class NewCardIn(BaseModel):
    title: Title
    description: Description = ""
    type: CardType = "task"
    column_id: str | None = None
    due_at: AwareDatetime | None = None
    labels: Labels = []
    assignee_ids: AssigneeIds = []
    items: Annotated[list[ItemText], Field(max_length=100)] = []


class CardPatchIn(BaseModel):
    """Only the fields sent change. ``due_at`` may be null (it clears the date); the others may
    not be."""

    title: Title | None = None
    description: Description | None = None
    due_at: AwareDatetime | None = None
    labels: Labels | None = None
    assignee_ids: AssigneeIds | None = None
    type: CardType | None = None

    @model_validator(mode="after")
    def _nothing_to_clear_but_the_date(self) -> Self:
        for name in self.model_fields_set - {"due_at"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class DoneIn(BaseModel):
    done: bool


class HiddenIn(BaseModel):
    hidden: bool


class MoveIn(BaseModel):
    column_id: str
    index: int | None = Field(default=None, ge=0, le=100000)


class NextTripIn(BaseModel):
    title: Title


class CardOut(BaseModel):
    id: str
    board_id: str
    column_id: str
    type: CardType
    title: str
    description: str
    position: int
    due_at: datetime | None
    labels: list[str]
    status: Literal["open", "done"]
    done_at: datetime | None
    assignee_ids: list[str]
    # Whether the person asking has hidden it for themselves; nobody else's choice shows here.
    hidden: bool
    created_by: str | None
    created_at: datetime
    updated_at: datetime
    items_total: int
    items_checked: int

    @classmethod
    def of(
        cls, card: Card, *, assignee_ids: list[str], hidden: bool, total: int, checked: int
    ) -> CardOut:
        return cls(
            id=card.id,
            board_id=card.board_id,
            column_id=card.column_id,
            type=card.type,
            title=card.content["title"],
            description=card.content["description"],
            position=card.position,
            # The row may still hold the offset the caller sent; the API always speaks UTC.
            due_at=card.due_at.astimezone(UTC) if card.due_at else None,
            labels=list(card.labels),
            status=card.status,
            done_at=card.done_at,
            assignee_ids=sorted(assignee_ids),
            hidden=hidden,
            created_by=card.created_by,
            created_at=card.created_at,
            updated_at=card.updated_at,
            items_total=total,
            items_checked=checked,
        )


class CardDetailOut(CardOut):
    items: list[ChecklistItemOut]


class DonePageOut(BaseModel):
    cards: list[CardOut]
    next_cursor: str | None
