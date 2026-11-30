---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: landed
proof: "`AGENTS.md`"
supersedes: nothing
amends: ADR-004 §Decision (the list of principles)
consulted: the family, in interviews (v0.3 spec)
---
# ADR-011 — erelong's doctrine adds P9, no AI on family data, and P10, it mustn't feel like an AI app

## Decision

The doctrine is P1 to P10. ADR-004's eight stand, and two join them:

- **P9 No AI on family data, ever.** erelong has no AI features, opt-in or not. No family data goes to an AI
  service, through the app or any integration. The AI helpers used to build erelong work only with made-up test
  data: every fixture and seed is invented.
- **P10 It mustn't feel like an AI app.** Plain, calm wording; no chatty cheer, no sparkles, no "AI-powered" or
  "smart" labels; no generic template look. erelong's look is its own.

Both go into the Doctrine section of `AGENTS.md`.

## Context

- Every family interview that was asked about AI chose no AI features in the app and no family data sent to an
  AI company. Some would have allowed opt-in features; one member had not been asked. Chris Wells ruled "never",
  the strictest of the answers given (v0.3 spec §3 and §5, C3). The recommendation was to ask the remaining member
  first: overruled.
- P10 came from an interview's "avoid making it feel like an ai app" (v0.3 spec §3).
- Chris Wells ruled that both join the doctrine (bbq record `docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q5). The spec
  is kept out of git (ADR-003). ADR-004's revisit-when is met.
- "Family data" means anything a member enters into erelong. Build sessions may read the design spec (record,
  Defaulted).

Drivers:
- the family's trust in what happens to their data
- every agent reads the doctrine; few read the spec
- binds integrations and how the builders test

## Alternatives

### Both join the doctrine (chosen: every session sees them)
- Good: an agent meets both rules on every session, not only when it opens the spec.
- Bad: two more principles to weigh every option against.

### Only P9 joins
- Good: the doctrine keeps to rules about function and data.
- Bad: P10 would live only in the spec, which agents may never read.

### Neither: keep them in the spec
- Good: the doctrine stays as ratified.
- Bad: the spec is out of git, so the rules could be missed.

## Consequences

- v0.2's integration and ecosystem ideas (spec v0.2 lines 282–287) may not forward data to an AI service.
- Copy is checked against P10, starting with the celebration wording (spec v0.2 line 221).
- ADR-004 gets a History note and a banner at its Decision pointing here, in the same commit.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's ruling on v0.3 open question C3 and the napkin
  bbq Q5.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
- 2026-11-30: built in `AGENTS.md`. Earlier values: `built: not started`; `proof: queued in this session, after ratification, for the Doctrine of `AGENTS.md``.
