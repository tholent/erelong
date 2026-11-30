"""The published API schema is a contract: a change shows up in the diff of backend/openapi.json,
which ``scripts/export_openapi.py`` writes."""

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def test_the_committed_schema_matches_the_code() -> None:
    sys.path.insert(0, str(BACKEND / "scripts"))
    try:
        from export_openapi import schema
    finally:
        sys.path.pop(0)
    assert (BACKEND / "openapi.json").read_text() == schema(), (
        "the API changed: run `uv run python scripts/export_openapi.py` and commit openapi.json"
    )
