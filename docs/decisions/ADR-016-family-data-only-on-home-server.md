---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: not started
proof: "queued for M1's walkthrough (`docs/arcs/m1/README.md`, last row)"
supersedes: nothing
amends: nothing
---
# ADR-016 — The family's erelong runs only on the home server, and gibson holds made-up data only

## Decision

From the M1 walkthrough on, the family's own erelong runs on the home server, never on gibson. Gibson, where the
agents run, keeps a development copy holding made-up data only. No agent is given access to the home server, its
volume, its logs or its backups.

## Context

- P9 (ADR-011): no family data to an AI service, through the app or any integration; build and test only with
  made-up data. The agent runs on gibson, and gibson was M0's test host (ADR-010, Amendment).
- The walkthrough and grocery run put real family data into erelong for the first time (ADR-010, **M1**).
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q11).

Drivers:
- P9 is a "never", so it should rest on a wall, not on an agent obeying a rule

## Alternatives

### Family copy on another host (chosen: an agent cannot read what is not there)
- Good: P9 holds even if an agent errs.
- Bad: Chris Wells runs every family-copy step himself; agents cannot debug it directly.

### Same host, separate volume
- Good: one machine to run.
- Bad: relies on agents never touching the volume.

### Separate Linux user on gibson
- Good: a file-permission wall on one host.
- Bad: still one machine with the agent on it; easy to weaken by mistake.

## Consequences

- Problems on the family copy reach agents only as Chris Wells's own words or made-up reproductions.
- Stage 4 writes the home-server guide (`docs/home-server.md`) that Chris Wells follows.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q11.
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written?") was removed, answered by this ratification.
