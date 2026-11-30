---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: architecture
built: not started
proof: "queued for M1 stage 3 (`docs/arcs/m1/README.md`)"
supersedes: nothing
amends: nothing
---
# ADR-019 — Ticks made with no signal wait on the phone and send when it returns

## Decision

Open trip cards and Today work with no signal. A tick made offline is kept on the phone and sent when the signal
returns. Each tick carries the state it sets (ticked or not), never "flip it", so sending it twice is harmless. The
last tick to reach the server wins for that item. A queued tick for an item deleted meanwhile is dropped quietly.

## Context

- Stores often have poor signal, and M1 is done when the family does a real grocery run (ADR-010, **M1**). v0.2
  §9.2 planned to cache Today and open trip cards and queue ticks (the napkins are out of git, ADR-003).
- The family's copy is reachable on the home network only (ADR-020), so in a store the phone is always offline.
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q8); the conflict rule was defaulted there,
  with a veto.

Drivers:
- the grocery run must survive a dead spot

## Alternatives

### Trip cards and Today offline, ticks queued (chosen: the grocery run works anywhere)
- Good: the finish line holds in any store.
- Bad: a service worker, a queue and a conflict rule to build and test.

### Read-only offline
- Good: smaller.
- Bad: you can see the list but not tick it.

### Online only
- Good: smallest.
- Bad: with home-network-only reach, the list would not work in a store at all.

## Consequences

- Later features that change items (M2 responses, quick-add) follow the same "carry the state, last wins" rule.
- A browser test goes offline, ticks and comes back (ADR-021).

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q8 and its Defaulted list.
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written, with last-tick-wins? (veto: ask for a notice when two people's ticks crossed)") was removed, answered by this ratification.
