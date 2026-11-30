---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: not started
proof: queued for the M0 session's tooling (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)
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
