from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class TodayCardOut(BaseModel):
    id: str
    board_id: str
    board_name: str
    column_id: str
    type: Literal["task", "trip"]
    title: str
    due_at: datetime | None
    # True when it has a due date that has passed.
    overdue: bool
    assignee_ids: list[str]
    items_total: int
    items_checked: int


class TodayOut(BaseModel):
    cards: list[TodayCardOut]
    # How many cards are on the list in all, how many are shown, and whether "show more" has more.
    total: int
    shown: int
    more: bool
