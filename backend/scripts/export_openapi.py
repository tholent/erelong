"""Writes the API's OpenAPI schema to backend/openapi.json (the contract test compares against it).

Generated: regenerate it last, with ``uv run python scripts/export_openapi.py``; never merge it.
"""

import json
import sys
import tempfile
from pathlib import Path

from erelong.app import create_app
from erelong.config import Settings

TARGET = Path(__file__).resolve().parent.parent / "openapi.json"


def schema() -> str:
    with tempfile.TemporaryDirectory() as data:
        app = create_app(Settings(data_dir=Path(data)))
        return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    TARGET.write_text(schema())
    sys.stdout.write(f"wrote {TARGET}\n")
