"""Shapes for boards, who sees them, and their columns."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from erelong.api.schemas import Name

Kind = Literal["kanban", "lists"]
Visibility = Literal["household", "private", "shared"]
View = Literal["cards", "checklist"]
# Ids of members; the list is checked against the household by the route.
MemberIds = Annotated[
    list[Annotated[str, Field(min_length=1, max_length=40)]], Field(max_length=200)
]


class PersonOut(BaseModel):
    id: str
    name: str


class ColumnOut(BaseModel):
    id: str
    board_id: str
    name: str
    position: int
    is_done: bool


class BoardOut(BaseModel):
    id: str
    name: str
    kind: Kind
    visibility: Visibility
    owner_id: str
    # True when the caller owns it: only the owner renames it or changes who sees it.
    mine: bool
    # The view this caller gets: their own choice, else the one the board's kind gives.
    view: View
    # The caller's own "hide for me"; nobody else is told.
    hidden: bool
    created_at: datetime
    # Who can see this board (owner first, then the rest by name) and the same in a few plain
    # words from the caller's point of view. Only people who can see the board are ever given them.
    sees: list[PersonOut]
    label: str


class BoardDetailOut(BoardOut):
    columns: list[ColumnOut]


class BoardIn(BaseModel):
    name: Name
    kind: Kind = "kanban"
    visibility: Visibility = "household"
    shared_with: MemberIds = Field(default_factory=list)


class BoardPatch(BaseModel):
    name: Name | None = None
    kind: Kind | None = None
    visibility: Visibility | None = None
    shared_with: MemberIds | None = None


class HiddenIn(BaseModel):
    hidden: bool


class ViewIn(BaseModel):
    # Required, so that an empty body is not mistaken for "go back to the default" (null).
    view: View | None


class ColumnIn(BaseModel):
    name: Name
    is_done: bool = False


class ColumnPatch(BaseModel):
    # Whether a column is the done column is fixed when it is made.
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    position: int | None = None
