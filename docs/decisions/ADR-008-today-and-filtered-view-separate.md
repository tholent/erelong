---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: not started
proof: Today queued for M1; the filtered view for the bbq of the milestone that builds it (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`)
supersedes: nothing
amends: nothing
consulted: the family, in interviews (v0.3 spec)
---
# ADR-008 — Today and the filtered "all my lists" view are separate screens, and each member picks which one opens

## Decision

erelong has two personal screens. **Today** is the short list ranked by score (spec v0.2 line 124; P1). **All my
lists** shows several lists at once, with lists ticked on and off, a personal star and sorting by date. Each
member chooses what the app opens on, and Today is no longer the default on phones.

## Context

- In the family interviews nobody chose Today as their opening screen, everyone wanted to choose it themselves,
  and a filtered view across lists was asked for (v0.3 spec §2.1, A1 and A3). Chris Wells ruled to keep both as
  separate screens (v0.3 spec §5, C4; bbq record `docs/bbq/2026-11-30-napkin-v0.3-m0.md`, From the napkins). The
  spec is kept out of git (ADR-003).
- P1 (ADR-004) names a Today view.

Drivers:
- P1 Visible, but limited
- each member opens on what suits them
- fewer screens to build and learn

## Alternatives

### Two separate screens (chosen: each does one job, and P1's Today stays as it is)
- Good: Today stays short and ranked; the filtered view can grow without crowding it.
- Bad: two screens to build, and one more choice for members.

### Merge them into one view with two sort orders (overruled)
- Good: one screen, with Today as the "what matters now" sort.
- Bad: Today's cap and ranking get mixed in with a view built for seeing everything.

### Drop Today
- Good: the least to build.
- Bad: would need ADR-004 amended, and loses the short daily view P1 is built on.

## Consequences

- A member setting for the opening screen; the API serves both views.
- The star is personal and separate from nudge weight (v0.3 spec, A3).

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's ruling on v0.3 open question C4.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
