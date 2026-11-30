"""The order of Today (ADR-023). One function, so M2 can swap in the nudge score by replacing it."""

from collections.abc import Sequence

from erelong.models import Card


def order_for_today(cards: Sequence[Card]) -> list[Card]:
    """Cards with a due date first, soonest first (so overdue ones lead), then cards with none.
    Within each, and among cards due at the same moment, the newest created comes first."""
    newest_first = sorted(cards, key=lambda card: (card.created_at, card.id), reverse=True)
    # Python's sort is stable, so the due-date sort keeps the newest-first order among ties.
    dated = sorted(
        ((card.due_at, card) for card in newest_first if card.due_at is not None),
        key=lambda pair: pair[0],
    )
    undated = [card for card in newest_first if card.due_at is None]
    return [card for _, card in dated] + undated
