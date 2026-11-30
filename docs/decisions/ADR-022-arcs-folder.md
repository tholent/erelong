---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: landed
proof: "docs/arcs/m1/README.md"
supersedes: nothing
amends: nothing
---
# ADR-022 — Each multi-session arc keeps its board and prompts in `docs/arcs/<milestone>/`

## Decision

Work that runs over several sessions (an arc) keeps one folder, `docs/arcs/<milestone>/`, holding a `README.md`
board and each next lead's prompt as `<milestone>-PROMPT-<date>.md`. Each later milestone gets its own folder. The
bbq record that plans an arc stays in `docs/bbq/`.

## Context

- AGENTS.md: keep `docs/` tidy, with no loose dated files at its top level.
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q17). The folder and its line in AGENTS.md
  (*Where things live*) landed with that record.

Drivers:
- one place a fresh lead looks first

## Alternatives

### `docs/arcs/m1/` (chosen: plans and running notes kept apart)
- Good: a lead finds the board in one place.
- Bad: one more folder under `docs/`.

### `docs/bbq/m1/`
- Good: fewer top-level folders.
- Bad: mixes plans with running notes.

### `docs/milestones/m1/`
- Good: named for the milestone.
- Bad: no real difference; an arc need not be a milestone.

## Consequences

- Each lead reads the board first and writes the next prompt beside it.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q17.
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written?") was removed, answered by this ratification.
