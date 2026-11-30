---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: not started
proof: live presence queued for M1 with live updates (ADR-010); the history for the bbq of the milestone that builds it
supersedes: nothing
amends: nothing
consulted: the family, in interviews (v0.3 spec)
---
# ADR-007 — Shared boards show live presence and keep a 30-day history, with a personal off switch

## Decision

- **Live presence:** people on the same board see each other's faces and what each is editing, only while they
  are there. Presence is never stored.
- **History:** shared boards keep a history of changes, with names, for 30 days; then it is deleted. Private
  boards keep no history at all.
- **A personal off switch:** a member who turns it on never shows a face, and their changes are logged without
  their name.
- **Still never:** "online now", "last seen", read receipts.

## Context

- v0.2 rules out monitoring: read receipts, "last seen" and activity tracking of specific members (spec v0.2
  lines 53, 207). Most of the family interviews asked for live presence and a history of changes on shared
  boards; the worry that it feels like being watched was also raised. The plan above was built from both, and
  Chris Wells ruled it as written (v0.3 spec §4 and §5, C2; bbq record `docs/bbq/2026-11-30-napkin-v0.3-m0.md`,
  From the napkins). The spec is kept out of git (ADR-003).
- The history is "for active list creation, not really a whole record", which sets the 30 days.

Drivers:
- live collaboration on shared lists
- nobody should feel watched
- P3 Everything goes both ways: the same rules for every member

## Alternatives

### Presence, a 30-day history and an off switch (chosen: answers both the wish and the worry)
- Good: covers what most asked for and the conditions that made it acceptable to the one who objected.
- Bad: more to build than either extreme, and a purge job to run.

### The same, with a different keep time
- Good: a longer history serves looking back.
- Bad: the longer it is kept, the more it becomes a record.

### Only the off switch, history kept until deleted
- Good: simpler; no purge.
- Bad: becomes the lasting record the interviews did not want.

### Neither: keep v0.2's rule
- Good: nothing that can feel like watching.
- Bad: goes against what most of the family asked for.

## Consequences

- Tests: a change on a private board writes no history; history older than 30 days is gone after the purge; with
  the off switch on, no presence is sent and history rows carry no name.
- The non-goal in v0.2 line 53 is narrowed to exactly this; anything beyond it still needs a new ADR.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's ruling on v0.3 open question C2.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
