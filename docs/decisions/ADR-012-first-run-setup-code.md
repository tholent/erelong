---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: architecture
built: not started
proof: queued for the M0 session (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)
supersedes: nothing
amends: nothing
---
# ADR-012 — The household and its first adult are created with a one-time setup code from the server's log

## Decision

On first start, while no household exists, the server prints a one-time setup code to its log. The setup page,
which creates the household and the first adult account, asks for that code. Once the household exists, the code
is spent and the setup page no longer works.

## Context

- Chris Wells ruled it in the napkin bbq (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q12).
- Whoever completes setup becomes an adult with household powers (spec v0.2 lines 134–143), so the page must not
  be claimable by whoever reaches it first.
- Login code gets a review by an Opus 5.5 worker in M0 (record, Q2).

Drivers:
- a stranger must not take over a fresh install
- setup should not need a terminal

## Alternatives

### A one-time setup code (chosen: safe, and done in the browser)
- Good: only someone who can read the server's log can finish setup.
- Bad: the owner has to find the code in the log.

### A command on the server (`erelong init`)
- Good: nothing exposed on the web at all.
- Bad: needs a terminal, and is easy to get wrong in a container.

### Whoever opens it first
- Good: the easiest.
- Bad: anyone who reaches the page first becomes the admin.

## Consequences

- Tests: the setup page refuses a wrong code and any request after the household exists; the code is printed
  once and only while no household exists.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the napkin bbq Q12.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
