"""Fill a fresh erelong with made-up data to look at (made-up names only, P9; never run this
against the family's real server).

    uv run python scripts/demo_seed.py --code 7QMW-X2K9-PD4T            # http://localhost:8000
    uv run python scripts/demo_seed.py --code ... --base http://gibson:8000

It uses only the public API. Start the server first with
``ERELONG_FEATURES=boards,cards,appearance,trips,offline,install,today,views,sharing,pictures``;
the setup code is in the server's log.
Sign in afterwards as Robin, with the password printed at the end.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from http.cookiejar import CookieJar
from typing import Any

PASSWORD = "a long password here"  # noqa: S105 (made up, for a throwaway demo)


class Client:
    def __init__(self, base: str) -> None:
        if not base.startswith(("http://", "https://")):
            sys.exit("--base must start with http:// or https://")
        self.base = base.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        request = urllib.request.Request(  # noqa: S310 (scheme checked in __init__)
            self.base + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Origin": self.base},
        )
        try:
            with self.opener.open(request) as response:
                text = response.read()
        except urllib.error.HTTPError as problem:
            sys.exit(f"{method} {path} gave {problem.code}: {problem.read().decode()[:300]}")
        return json.loads(text) if text else None


def seed(client: Client, code: str) -> str:
    client.call(
        "POST",
        "/api/v1/setup",
        {
            "code": code,
            "household_name": "The Test House",
            "name": "Robin",
            "password": PASSWORD,
            "tz": "UTC",
        },
    )
    for name in ("Jordan", "Sam", "Quinn"):
        client.call("POST", "/api/v1/members", {"name": name, "role": "member", "tz": "UTC"})
    people = {m["name"]: m["id"] for m in client.call("GET", "/api/v1/members")}
    board = client.call(
        "POST",
        "/api/v1/boards",
        {
            "name": "Weekend jobs",
            "kind": "kanban",
            "visibility": "shared",
            "shared_with": [people["Jordan"], people["Sam"]],
        },
    )
    columns = {c["name"]: c["id"] for c in board["columns"]}
    now = datetime.now(UTC)

    def card(
        title: str,
        column: str,
        due: datetime | None = None,
        who: tuple[str, ...] = (),
        items: tuple[str, ...] = (),
    ) -> None:
        client.call(
            "POST",
            f"/api/v1/boards/{board['id']}/cards",
            {
                "title": title,
                "column_id": columns[column],
                "due_at": due.isoformat() if due else None,
                "assignee_ids": [people[name] for name in who],
                "items": list(items),
            },
        )

    # Robin's own list for Today: overdue, due today, due later, and undated (nine open in all, so
    # Today shows seven and "Show more" has two more).
    card("Book the dentist", "To do", now - timedelta(days=3), ("Robin",))
    card("Call the plumber", "To do", now - timedelta(days=1), ("Robin",))
    card("Renew the library books", "Doing", now.replace(hour=23, minute=59), ("Robin",))
    card("Water the plants", "To do", None, ("Robin",))
    card("Order the new curtains", "To do", None, ("Robin", "Sam"))
    card("Clean the gutters", "Doing", now + timedelta(days=12), ("Robin",))
    card(
        "Sort the garage shelves",
        "To do",
        now + timedelta(days=1),
        ("Robin", "Jordan", "Sam"),
        (
            "Clear the floor",
            "Label the boxes",
            "Sweep behind the shelves",
            "Move the paint tins",
            "Put the tools back",
        ),
    )
    card("Return the ladder", "To do", None, ("Robin",))
    card("Paint the gate", "Doing", now + timedelta(days=9), ("Sam",))
    card("Fix the porch light", "Done")
    card("Buy compost", "Done", None, ("Robin",))
    groceries = client.call(
        "POST", "/api/v1/boards", {"name": "Groceries", "kind": "lists", "visibility": "household"}
    )
    # A trip card (needs the `trips` switch to show as a shop list); two items start ticked.
    saturday = client.call(
        "POST",
        f"/api/v1/boards/{groceries['id']}/cards",
        {
            "title": "Saturday shop",
            "type": "trip",
            "due_at": (now + timedelta(days=2)).isoformat(),
            "assignee_ids": [people["Robin"]],
            "items": [
                "Milk",
                "Brown bread",
                "Eggs",
                "Bananas",
                "Cheddar",
                "Pasta",
                "Tinned tomatoes",
                "Washing-up liquid",
                "Porridge oats",
                "Apples",
            ],
        },
    )
    for found in saturday["items"][:2]:
        client.call(
            "PUT",
            f"/api/v1/cards/{saturday['id']}/items/{found['id']}/checked",
            {"checked": True},
        )
    client.call(
        "POST", "/api/v1/boards", {"name": "My own list", "kind": "kanban", "visibility": "private"}
    )
    old = client.call(
        "POST", "/api/v1/boards", {"name": "Old plans", "kind": "kanban", "visibility": "household"}
    )
    client.call("PUT", f"/api/v1/boards/{old['id']}/hidden", {"hidden": True})
    return str(board["id"])


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--code", required=True, help="the setup code from the server's log")
    parser.add_argument("--base", default="http://localhost:8000", help="where erelong is running")
    args = parser.parse_args()
    seed(Client(args.base), args.code)
    print(f"Made-up household ready. Sign in as Robin with the password: {PASSWORD}")


if __name__ == "__main__":
    main()
