---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: not started
proof: "queued for M1 stage 1, the `backup` command (`docs/arcs/m1/README.md`)"
supersedes: nothing
amends: nothing
---
# ADR-017 — From the M1 walkthrough on, every update keeps the family's data

## Decision

From the M1 walkthrough on, every update ships a tested database migration, and erelong has a `backup` command
that makes a consistent copy of its data. "Start a new volume" is never again an answer to a problem.

## Context

- Today a forgotten password means a new volume (`docs/home-server.md`, "If something is wrong"; STATUS, Known
  debt). Once the family uses erelong, a new volume loses their lists.
- v0.2 §9.4 already planned a `backup` command; the napkins are out of git (ADR-003).
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q14).

Drivers:
- the family must be able to trust their lists will still be there

## Alternatives

### From the walkthrough on (chosen: the rule starts when there is family data to protect)
- Good: no migration upkeep while only made-up data exists.
- Bad: a habit to switch on at a set moment.

### From now
- Good: no habit to unlearn later.
- Bad: slower now, for data nobody needs.

### Not until v1.0.0
- Good: fastest to build.
- Bad: the family could lose lists after any update.

## Consequences

- Each migration has a test that upgrades a database made by the previous release.
- ADR-018 (password reset) removes the most common reason for a new volume.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q14.
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written?") was removed, answered by this ratification.
