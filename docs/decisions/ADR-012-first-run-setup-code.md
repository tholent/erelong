---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: architecture
built: landed
proof: "backend/tests/test_setup.py::test_once_set_up_the_page_refuses_everyone_even_with_the_old_code"
supersedes: nothing
amends: nothing
---
# ADR-012 — The household and its first adult are created with a one-time setup code from the server's log

## Decision

> 2026-11-30: ADR-018 (proposed) would let the owner print a new setup code after setup, with an environment
> flag at start, to recover an adult's password. Until it is ratified, this Decision stands as written.
> 2026-11-30: ADR-018 is ratified; the flag is `ERELONG_NEW_SETUP_CODE`. Read this Decision with ADR-018.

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
- 2026-11-30: amended by the M0 session; ratified by Chris Wells the same day ("adr012 -- ratified"); see the Amendment below. Header changed by the M0 close-out: earlier values `built: not started` and `proof: queued for the M0 session (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)`.
- 2026-11-30: ADR-018 (proposed) amends this Decision: a new setup code can be printed after setup, by an environment flag at start, to recover an adult's password. A banner at the Decision points there.
- 2026-11-30: ADR-018 ratified by Chris Wells; the banner at the Decision says so.

## Amendment — 2026-11-30, the M0 session (ratified by Chris Wells, 2026-11-30)

Touches: Consequences ("Tests: the setup page refuses a wrong code and any request after the household exists; the
code is printed once and only while no household exists"). A review of the login code by an Opus 5.5 worker found
that counting wrong guesses against the code let a stranger retire the owner's code at will. The change was made by the lead during the
M0 build and reported in the build report; Chris Wells has not ruled on it separately. It makes the code harder to
use up, not easier to guess, so it narrows nothing the ADR promised.

1. The code is no longer replaced after wrong tries. Wrong guesses are held against the address that made them
   (20 in 15 minutes, then that address waits), so a stranger cannot use the owner's code up. The code is about 59
   bits, which is not guessable at that rate.
2. Everything else stands: printed to the log at start while no household exists, kept in memory only, spent when
   the household is made, and refused to everyone afterwards.
3. Tests: `backend/tests/test_setup.py::test_wrong_guesses_cost_the_guesser_not_the_owner`.

Ratified by Chris Wells on 2026-11-30, word for word: "adr012 -- ratified". The amendment above now stands as ruled.
