#!/usr/bin/env python3
"""Stops a commit that adds a word from the private list (ADR-015).

The list is one word or phrase per line in docs/napkins/private-words.txt, which is out of git (ADR-003),
or in the file named by ERELONG_PRIVATE_WORDS. The check reads the staged change, and for each added
line that contains a listed word (any case) it prints the file and line number, never the word or
the list. It also stops any staged file under docs/napkins/ (or the old napkins/).

If the list file is missing: on a machine that has a docs/napkins/ folder (Chris Wells's) the commit is
stopped, because the list is expected there; with no docs/napkins/ folder at all (an outside
contributor's clone) it warns and lets the commit through.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

# Where the napkins live (docs/napkins since 2026-12-01) and where they used to; a staged file under either is stopped.
NAPKIN_FOLDERS = ("docs/napkins/", "napkins/")
HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,\d+)? @@")


def git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout


def load_words(path: Path) -> list[str]:
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line.casefold())
    return words


def added_lines(diff: str) -> list[tuple[str, int, str]]:
    """(file, line number, text) for each line the staged change adds."""
    found: list[tuple[str, int, str]] = []
    current, number = "", 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[4:].removeprefix("b/") if line != "+++ /dev/null" else ""
        elif (match := HUNK.match(line)) is not None:
            number = int(match.group(1))
        elif line.startswith("+") and current:
            found.append((current, number, line[1:]))
            number += 1
    return found


def main() -> int:
    root = Path(git("rev-parse", "--show-toplevel").strip())
    staged = git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()
    stopped = False

    for name in staged:
        if name.startswith(NAPKIN_FOLDERS):
            print(f"privacy-guard: {name} is under the napkins folder, which never goes in git (ADR-003).")
            stopped = True

    override = os.environ.get("ERELONG_PRIVATE_WORDS")
    path = Path(override) if override else root / "docs" / "napkins" / "private-words.txt"
    if not path.is_file():
        if override or (root / "docs" / "napkins").is_dir():
            print(f"privacy-guard: the private word list is missing ({path.name}); not committing.")
            print("Create it (one word or phrase per line) so the check can run, ADR-015.")
            return 1
        print("privacy-guard: no private word list here (no docs/napkins/ folder); check skipped.")
        return 1 if stopped else 0

    words = load_words(path)
    diff = git("diff", "--cached", "--unified=0", "--no-color", "--diff-filter=ACMR")
    for name, number, text in added_lines(diff):
        folded = text.casefold()
        if any(word in folded for word in words):
            print(f"privacy-guard: a private word is on {name}:{number}")
            stopped = True
    if stopped:
        print("Commit stopped. Take the line out, or ask Chris Wells to change the list.")
    return 1 if stopped else 0


if __name__ == "__main__":
    sys.exit(main())
