"""Who a new member is given to be: the colour that goes beside their initial (ADR-024)."""

from collections import Counter
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from erelong.models import COLOURS, Member


def colour_for_next(taken: Iterable[str]) -> str:
    """The first colour, in the fixed order, that none of ``taken`` has; when all eight are taken,
    the one used least, the earliest in the order among those tied."""
    used = Counter(taken)
    return min(COLOURS, key=lambda colour: (used[colour], COLOURS.index(colour)))


def next_colour(db: Session, household_id: str) -> str:
    """The colour to give the next member of this household.

    Colour is not unique-constrained: two adults adding people in the same instant could be given
    the same colour. That costs nothing but a repeat, which the person can change, so no lock is
    taken. The fallback to the least-used colour is the same rule, which keeps repeats even."""
    rows = db.scalars(select(Member.color).where(Member.household_id == household_id))
    return colour_for_next(rows)
