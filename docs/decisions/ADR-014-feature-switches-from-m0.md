---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: architecture
built: landed
proof: "backend/tests/test_features.py::test_a_switched_off_feature_is_reported_off_and_refused"
supersedes: nothing
amends: nothing
---
# ADR-014 — Feature switches are built in M0, and every new feature from M1 on lands switched off

## Decision

M0 builds a small set of on/off switches: the server reads them from its configuration, and the public API reports
them so the web app can hide what is switched off. From M1 on, each new feature members can see lands switched
off and tested, and is switched on once Chris Wells approves how it looks. The login page is not behind a switch.

## Context

- `AGENTS.md`, Engineering craft: "Land a new feature switched off behind a flag, tested, until the owner approves
  how it looks." The earlier bbq left how it applies to M0 (`docs/bbq/2026-11-27-napkin-design-spec.md`,
  Defaulted); Chris Wells ruled it in the napkin bbq (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q14).
- The web app reads them through the public API, as everything else (P8).

Drivers:
- the craft rule needs a mechanism before the first real feature
- nothing to retrofit later

## Alternatives

### Build them in M0, use them from M1 (chosen: ready before the first feature)
- Good: M1's features land switched off from day one.
- Bad: a little more in M0 with nothing to switch yet.

### Build them when M1 needs them
- Good: M0 stays smaller.
- Bad: M1's first feature has to build the switches and itself at once.

## Consequences

- A test shows a switched-off feature is hidden by the web app and refused by its endpoints.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the napkin bbq Q14.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
- 2026-11-30: header and build facts recorded by the M0 session; see the Amendment below. Header changed by the M0 close-out: earlier values `built: not started` and `proof: queued for the M0 session (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)`.

## Amendment — 2026-11-30, the M0 session

Touches: header only. The switches are built as ruled: the server reads them from `ERELONG_FEATURES`, the public
API reports them at `/api/v1/features`, a switched-off feature's endpoints answer 404 (`require_feature`), and the
web app hides what is off (`web/src/lib/Feature.svelte`). Tests: `backend/tests/test_features.py` and
`web/src/lib/features.test.ts`. A switch name the server does not know stops it from starting. No switches exist yet.
