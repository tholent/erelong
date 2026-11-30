---
status: proposed
status-note: drafted 2026-11-30 from the user's answers; awaiting ratification
owner: Chris Wells
kind: design
built: not started
proof: "queued for M1 stage 1, with an Opus review (`docs/arcs/m1/README.md`)"
supersedes: nothing
amends: nothing
---
# ADR-018 — An adult can set a new password for another member

## Decision

An adult can set a new password for any other member of the household, other adults included. Setting it ends that
member's other sign-ins. An Opus 5.5 worker reviews it as security design before it lands.

## Context

- A forgotten password today means a new volume (STATUS, Known debt), which ADR-017 forbids once the family uses
  erelong. Passkeys come later, before v1.0.0 (ADR-010).
- Adults have equal powers, and only adults manage members (v0.3 A17; v0.2 §5.4; the napkins are out of git,
  ADR-003).
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q19). "Other adults included" and "other
  sign-ins end" were defaulted there, with a veto.

## Consequences

- A member who forgets a password asks an adult; an adult who forgets asks the other adult. A household with one
  adult still has no way back for that adult.
- The reset is visible to the member: their other sign-ins end.

## Asks left open

1. Ratify as written, adults included? (veto: limit it to members who are not adults)
2. Should a household with one adult get a way back, such as a new setup code from the server's log (ADR-012)?

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q19 and its Defaulted list.
