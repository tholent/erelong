---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: partial
proof: "e2e/tests/live-update.spec.ts; e2e/tests/offline.spec.ts"
owed: "the CI job `e2e` has not run on GitHub yet"
supersedes: nothing
amends: nothing
---
# ADR-021 — A few key journeys are tested in a real browser with Playwright, in CI, against the built image

## Decision

CI runs a few browser journeys with Playwright against the built Docker image. In M1 they are: sign in; make a
board and cards; tick a checklist in one browser and see it in a second within 2 seconds; go offline, tick, and
come back. `scripts/check` gains a line for them.

## Context

- The web tests today are component tests with a faked server (`web/src/routes/pages.test.ts`; STATUS, Known
  debt). Live updates (ADR-010) and offline ticks (ADR-019) can be proved only in a real browser.
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q15); the 2-second bound was defaulted there,
  from v0.3 A19 ("within a second or two").

Drivers:
- prove what component tests cannot

## Alternatives

### A few key journeys (chosen: covers live updates and offline, at a small cost)
- Good: catches what component tests can't.
- Bad: a new dependency and a slower CI.

### Every screen
- Good: broad coverage.
- Bad: much slower CI and more upkeep.

### By hand at each stage
- Good: no new tooling.
- Bad: live updates and offline go untested by machine.

## Consequences

- Playwright and its browsers join the dev dependencies and CI.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q15.
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written?") was removed, answered by this ratification.

## Amendment — 2026-12-01, M1 stage 3

Touches: header only. The four journeys are built in `e2e/` (sign in; make a board and cards; tick in two browsers
and see it within 2 seconds; go offline, tick, come back) and `scripts/e2e` runs them against the local server or a
built image; `scripts/check` gained an `e2e` result (`pass:4`, or `skip` where no browser is usable). They passed
here in both modes on 2026-12-01. The CI job `e2e` in `.github/workflows/ci.yml` is written but has not run on GitHub.
