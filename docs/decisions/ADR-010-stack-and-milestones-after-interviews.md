---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: architecture
built: landed
proof: "`docker-compose.yml`, `Dockerfile`, `.github/workflows/ci.yml`"
supersedes: nothing
amends: ADR-002 §Decision (versions, the host, and the M0 and M1 scope)
revisit-when: a change of stack after M0, which is a new ADR superseding ADR-002 and this one
---
# ADR-010 — erelong's stack moves to current versions, its host is a home server, and M0 and M1 grow

## Decision

ADR-002 stands, with these changes:

- **Versions.** Python 3.14 (ADR-002 said 3.12+); SQLAlchemy 2.1; SvelteKit 3 on the static adapter; Node 26 at
  build time, in the image's build stage and in CI. Passwords are hashed with pwdlib and Argon2.
- **Databases.** SQLite stays the default. PostgreSQL stays optional, and CI tests against both from M0.
- **The host.** No Raspberry Pi is involved. The family's erelong runs on a home server or NAS. The image is still
  built for `linux/amd64` and `linux/arm64`, each on native CI runners.
- **M0** is as v0.2 wrote it plus the skeleton of the server-sent events stream. It is done when
  `docker compose up` on the home server gives a login page. Login is by password; passkeys come before v1.0.0.
- **M1** adds live updates, cards or checklist as each member's view, hide for me, and finished things staying
  findable. It is done when the family has had a walkthrough and does a real grocery run with it.

## Context

- ADR-002's revisit-when is met: the v0.3 spec, written from the family interviews, changes the milestone plan.
- Chris Wells ruled the parts in the napkin bbq (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`): M0 scope Q4, no Pi Q8,
  the home server Q9, both arches Q10, passkeys later Q11; and in its stack review, Python R1, Node R2, Postgres in
  CI R3. M1's scope and finish line are v0.3 rulings C6 and C7 (v0.3 spec §5). The spec is kept out of git
  (ADR-003).
- Versions were read from PyPI, npm and Node's release schedule on 2026-11-30 (the record's Stack review): Python
  3.13 takes security fixes only; Node 20 ended 2026-04-30; Node 26 is supported to 2029-04-30.

Drivers:
- supported versions for the longest time
- live updates are a deal-breaker for using it at all
- M0 should stay small and proven

## Alternatives

### This plan (chosen: current versions, and live updates early)
- Good: the longest support from every part, and M1 starts with live updates already working.
- Bad: a bigger M0, and Postgres in CI adds time to every check.

### M0 as v0.2 wrote it (overruled)
- Good: the smallest M0.
- Bad: M1 would have to lay the live-update channel and build on it at once.

### ADR-002's versions unchanged (Python 3.13, Node 24)
- Good: what this machine has, or close to it.
- Bad: an earlier upgrade for both, and SvelteKit 3 does not run on this machine's Node 20.

### SQLite only until M5
- Good: faster checks now.
- Bad: Postgres problems pile up unseen until the public release.

## Consequences

- Chris Wells installs Docker and Node 26 on the dev machine before M0 (record, Q7 and R4).
- Chris Wells runs M0's finish line on the home server; the M0 session proves it on the dev machine first.
- ADR-002 gets a History note and a banner at its Decision pointing here, in the same commit.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answers to the napkin bbq Q4 and Q8–Q11, its
  stack review R1–R3, and v0.3 rulings C6 and C7.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
- 2026-11-30: amended by Chris Wells; see the Amendment below. Header changed by the M0 close-out: earlier values `built: not started` and `proof: queued for the M0 session (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)`.

## Amendment — 2026-11-30, Chris Wells

Touches: Decision, the **M0** bullet ("It is done when `docker compose up` on the home server gives a login page").
Agreed by Chris Wells in the M0 session (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q9, finish line).

Chris Wells, word for word: "gibson is the machine that claude is running on, but it is what will be used for
testing during the dev phase", and "I saw the setup page and was able to add myself and another adult.", and "go
ahead and mark m0 complete."

1. **Test host.** During the development phase the machine called gibson, which is also where the agent runs, is the
   test host. Chris Wells's run of `docker compose up` on gibson, from another machine on the network, met M0's
   finish line on 2026-11-30.
2. **Unchanged.** The family's own home server is still where the family will use erelong, and the image is still
   built for `linux/amd64` and `linux/arm64`. This amendment changes only where M0 was proved.
3. **Header.** `built` is `landed`: M0 is built and CI is green on main.
