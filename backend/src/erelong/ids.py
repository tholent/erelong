"""IDs are ULIDs: sortable and URL-safe (spec v0.2 §8.2)."""

from ulid import ULID


def new_id() -> str:
    return str(ULID())
