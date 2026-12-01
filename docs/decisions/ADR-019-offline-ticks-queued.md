---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: architecture
built: partial
proof: "e2e/tests/offline.spec.ts; web/src/lib/offline/offline.test.ts"
owed: "Today offline (stage 4); a look at it on a phone over https by Chris Wells; the stage 4 Opus review of the saved copy"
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

## Amendment — 2026-12-01, M1 stage 3

Touches: header only. Built behind the `offline` switch (needs `cards`). The phone keeps a small copy of what the
person has opened in its own IndexedDB (`web/src/lib/offline/store.ts`: 10 boards and 30 cards at most, only for the
signed-in member), and a service worker keeps only the app's own files and never touches `/api`
(`web/src/service-worker.ts`). A tick made with no signal waits, one per item with the state it sets, and is sent
when the signal returns; a 404 drops it quietly (`web/src/lib/offline/queue.ts`, `sync.ts`). Detail the builders chose
(veto any): an expired login keeps the waiting ticks for the same member, a different member signing in clears
everything; a deliberate Sign out clears everything. Offline Today waits for stage 4, where Today is built.
Browser proof: `e2e/tests/offline.spec.ts` passed in headless Chromium on 2026-12-01. A service worker needs an
https address (or localhost), so on a phone it works only once Caddy is in place (ADR-020, stage 4).
