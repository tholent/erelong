---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: landed
proof: "backend/tests/test_privacy_guard.py::test_a_listed_word_stops_the_commit_and_names_the_place_not_the_word"
supersedes: nothing
amends: nothing
---
# ADR-015 — A check before each commit stops any word from a private list kept out of git

## Decision

A pre-commit hook reads a list of private words (names, health terms, household details) from a file in
`napkins/`, which is out of git. If a staged change adds a line containing any of those words, the commit is
stopped and the hook names the file and line, never the word list. The hook is in the repository; the list never
is.

## Context

- Personal details have slipped into this public repository twice, each caught only after it was pushed. ADR-003
  says nothing personal from the napkins enters the repository; this turns that rule into a check ("Turn a future
  danger into a build error", `AGENTS.md`, Engineering craft).
- Chris Wells ruled it in the napkin bbq (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q15).

Drivers:
- care alone has failed twice
- the list itself must never be public

## Alternatives

### A local check before each commit (chosen: stops a slip before it can be pushed)
- Good: catches the slip on the machine, before it is public.
- Bad: only as good as the list, which someone has to keep up.

### No check
- Good: nothing to keep up.
- Bad: it has failed twice already.

## Consequences

- A test runs the hook against a made-up list and a staged change, and shows it stops the commit.
- The hook works only where the list exists, which is Chris Wells's machine.

## Left open

- What the hook does when the list file is missing (an outside contributor after M5 has none): stop the commit, or
  warn and let it through. The M0 session proposes; Chris Wells rules.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the napkin bbq Q15.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
- 2026-11-30: amended by Chris Wells; see the Amendment below. Header changed by the M0 close-out: earlier values `built: not started` and `proof: queued for the M0 session's tooling (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)`.

## Amendment — 2026-11-30, Chris Wells

Touches: **Left open** ("What the hook does when the list file is missing"). Ruled by Chris Wells on 2026-11-30.

Chris Wells, word for word: "let's follow your recommendation for the missing-list behavior". The recommendation
(`STATUS.md`, Waiting on Chris Wells; `scripts/privacy_guard.py`) was:

1. **Missing list on a machine with a `napkins/` folder:** the commit is stopped, because the list is expected there.
2. **No `napkins/` folder at all** (an outside contributor's clone): the hook says so and lets the commit through.
3. A list named in `ERELONG_PRIVATE_WORDS` that is missing also stops the commit, and any staged file under
   `napkins/` is stopped whatever the list says.

Defaulted, with a veto: the list lives at `napkins/private-words.txt`, one word or phrase per line, `#` for a note.
veto: name another path.

Header: `built` is `partial`. The check is written and tested, but is not yet installed in this clone's git hooks,
because with no list yet it would stop every commit here.

## Amendment — 2026-12-01, Chris Wells

Touches: the Amendment of 2026-11-30 (where the list lives). The napkins folder moved to `docs/napkins/` (ADR-003,
Amendment of 2026-12-01), so the list is now `docs/napkins/private-words.txt`; the rules for a missing list are the
same, read against `docs/napkins/`. Defaulted, with a veto: the hook still stops a staged file under the old
`napkins/` path too. veto: name otherwise.
- 2026-12-01: built is now landed: Chris Wells made the word list and installed the hook. Earlier value: `owed: "switching the hook on: Chris Wells makes napkins/private-words.txt, then runs `cd backend && uv run pre-commit install`"`; `built: partial`.
