---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: not started
proof: queued for M2, the nudge milestone (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, From the napkins)
supersedes: nothing
amends: nothing
consulted: the family, in interviews (v0.3 spec)
---
# ADR-006 — A nudge is anonymous unless its sender chooses to sign it

## Decision

A nudge is anonymous by default. When sending one, the sender may tick "add my name" for that nudge only, and the
recipient then sees who sent it. Unsigned is the default every time; signing is not a standing setting. The stored
`sender_id` stays as v0.2 has it: used for rate limits and abuse prevention, and never exposed by the UI or any API
scope. A signed nudge shows a name because its sender chose to add it.

## Context

- The family interviews split three ways on who nudged: keep it anonymous, let the sender choose, or always show
  who. Chris Wells ruled "the sender may sign it" (v0.3 spec §5, C1; bbq record
  `docs/bbq/2026-11-30-napkin-v0.3-m0.md`, From the napkins). The spec is kept out of git (ADR-003).
- v0.2 says recipients see only total weight, never who nudged (spec v0.2 lines 205–206, 274). This narrows that.
- Per-nudge rather than a standing setting was defaulted in the ruling, with a veto line (v0.3 spec §5, C1).

Drivers:
- P2 Signal, don't nag: a nudge should not read as one person leaning on another
- some family members want to know who nudged
- `sender_id` must stay unexposed

## Alternatives

### The sender may sign it (chosen: gives a name to those who want one while anonymous stays the default)
- Good: covers those who asked to know who nudged, and nobody is named who did not choose to be.
- Bad: a signed nudge can feel like nagging, which is what P2 guards against.

### Always anonymous (overruled)
- Good: what most of the interviews chose, and what v0.2 says.
- Bad: no way for a sender who wants to be known to say so.

### Always show who
- Good: plain and clear.
- Bad: goes against most of the interviews and against P2.

## Consequences

- The nudge API gains a per-nudge "signed" choice. A test shows an unsigned nudge never reveals its sender through
  any endpoint or scope, and a signed one shows the name only on that nudge.
- Rate limits, tiers and the quiet "a card you nudged got done" are unchanged (v0.2 §6).

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's ruling on v0.3 open question C1.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
