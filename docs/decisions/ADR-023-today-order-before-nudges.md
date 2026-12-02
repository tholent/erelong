---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: partial
proof: "backend/tests/test_today.py; web/src/routes/today/today.test.ts"
owed: "a look at the Today screen by Chris Wells (the `today` switch is off until then)"
supersedes: nothing
amends: nothing
revisit-when: M2 brings the nudge score
---
# ADR-023 — Until nudges arrive, Today shows a member's assigned cards by due date, then newest

## Decision

Until M2, Today shows the member's assigned open cards: overdue and due cards first, by date, then undated cards,
newest first. It shows 7, with "show more". M2 replaces this order with the nudge score without changing the
screen.

## Context

- Today ranks by score (v0.2 §5.3, §6.3; the napkins are out of git, ADR-003), but the score comes with nudges in
  M2, and Today is in M1 (ADR-010, **M1**). Today stays a separate screen from "all my lists" (ADR-008).
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q9).

Drivers:
- Today must be useful in M1 without nudges

## Alternatives

### Due soonest, then newest (chosen: plain, and M2 swaps it cleanly)
- Good: nothing new to explain; one ordering function to replace.
- Bad: no way to lift a card by hand until M2.

### Starred first, then due
- Good: a hand-picked top.
- Bad: brings the star (ADR-008's other screen) into M1.

### Leave Today to M2
- Good: a smaller M1.
- Bad: Today is in M1's scope as ruled.

## Consequences

- The ordering lives in one function that M2 replaces, with a test of the M1 order.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q9.
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written?") was removed, answered by this ratification.

## Amendment — 2026-12-01, M1 stage 4

Touches: header only. The order is built (`backend/src/erelong/today.py`, stage 1) and the screen is built behind the
`today` switch (`web/src/routes/today/+page.svelte`): rows in the server's order, 7 first, "Show more" asks for 7 more,
"Overdue" in words. Waiting for Chris Wells's look.
