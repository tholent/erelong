---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: design
built: not started
proof: "queued for M1 stage 1, with an Opus review (`docs/arcs/m1/README.md`)"
supersedes: nothing
amends: ADR-012 §Decision (a new setup code can be printed after setup, to recover an adult's password)
---
# ADR-018 — An adult can set a new password for any other member, and a flag at start gives a way back when no adult can

## Decision

An adult can set a new password for any other member of the household, other adults included. Setting it ends that
member's other sign-ins.

When no adult can sign in (a household with one adult who forgot their password), the owner starts the container
with the environment flag `ERELONG_NEW_SETUP_CODE` set, and the server prints a new one-time setup code to its log. That code lets whoever
holds it set a new password for an adult. It is spent when used. Without the flag, no code is printed, as ADR-012
has it.

An Opus 5.5 worker reviews both as security design before they land.

## Context

- A forgotten password today means a new volume (STATUS, Known debt), which ADR-017 forbids once the family uses
  erelong. Passkeys come later, before v1.0.0 (ADR-010).
- Adults have equal powers, and only adults manage members (v0.3 A17; v0.2 §5.4; the napkins are out of git,
  ADR-003).
- ADR-012 prints a setup code only while no household exists; reading the server's log already proves control of
  the server, so a code from the log is a fair way back.
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q19), then answered this ADR's asks on
  2026-11-30: "other adults are covered as well; a new setup code can be emited via ENV flag on container start".

## Consequences

- A member who forgets a password asks an adult; an adult asks another adult, or the owner restarts with the flag.
- The reset is visible to the member: their other sign-ins end.
- `ERELONG_NEW_SETUP_CODE` is documented in `docs/home-server.md`, with a line saying to remove it after use.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the M1 bbq Q19 and its Defaulted list.
- 2026-11-30: before ratification, Chris Wells answered both asks: "other adults are covered as well; a new setup
  code can be emited via ENV flag on container start". The title, Decision and `amends` were updated from it.
  Earlier values: `amends: nothing`; title "An adult can set a new password for another member"; asks "1. Ratify
  as written, adults included? (veto: limit it to members who are not adults)" and "2. Should a household with one
  adult get a way back, such as a new setup code from the server's log (ADR-012)?"
- 2026-11-30: before ratification, Chris Wells named the flag `ERELONG_NEW_SETUP_CODE`. Earlier value: ask "1. The flag's
  name. It is a name others will type, so it is yours to choose."
- 2026-11-30: ratified by Chris Wells ("Ratify all eight", ADR-016 to ADR-023). Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`. The section "Asks left open" ("1. Ratify as written?") was removed, answered by this ratification.
