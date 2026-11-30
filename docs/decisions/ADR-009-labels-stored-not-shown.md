---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: not started
proof: queued for M1, with cards (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`)
supersedes: nothing
amends: nothing
consulted: the family, in interviews (v0.3 spec)
revisit-when: a family member asks to see labels, or the M5 Trello import is built
---
# ADR-009 — Cards store labels, but no screen shows them in v1

## Decision

Cards keep a `labels` list in the data and the API, as v0.2 has it (spec v0.2 line 95), so a Trello import keeps
them. The web app shows no labels anywhere in v1.

## Context

- Nobody in the family interviews uses Trello's labels and colours, and clutter was the complaint they all shared
  about Trello (v0.3 spec §6). Chris Wells ruled "stored, not shown" (v0.3 spec §5, C5; bbq record
  `docs/bbq/2026-11-30-napkin-v0.3-m0.md`, From the napkins). The spec is kept out of git (ADR-003).

Drivers:
- less clutter on screen
- the M5 Trello import should lose nothing
- no data change if labels come back

## Alternatives

### Store them, don't show them (chosen: no clutter now, nothing to undo later)
- Good: the screen stays clean, and the data is ready if labels are wanted.
- Bad: a field nobody sees yet, which the API still has to carry and test.

### Show them, as Trello does
- Good: ready for anyone who starts using them.
- Bad: brings back the clutter.

### Drop them
- Good: the leanest.
- Bad: the Trello import loses them, and adding them later changes the stored data.

## Consequences

- The API reads and writes labels and its tests cover them; no web screen renders them.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's ruling on v0.3 open question C5.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
