# M1 arc — board

The plan is `docs/bbq/2026-11-30-m1.md`; its rules are cited below by question (Q1–Q20). Scope: ADR-010, **M1**.
Done when the family has had the walkthrough and done a real grocery run, and Chris Wells marks M1 complete.

Each lead reads this board first, works one stage (or part of one), updates its row, and writes the next lead's
prompt here as `m1-PROMPT-<date>.md`.

| stage | what | Opus review | Chris Wells looks | state |
|---|---|---|---|---|
| 1 | The whole M1 API with tests: boards (three visibilities), columns, cards (task, trip), checklists, assignees, due dates, labels stored, hide for me, done list, Today's order (Q9), live-update events; allowed hosts from the domain, adult password reset (Q19); `backup` command (Q14) | visibility on every endpoint and the event stream; password reset | the API's shape on `/docs` | **built and reviewed; API shape approved by Chris Wells 2026-12-01; F2 and the defaults still open** (switches off; see Stage 1 notes) |
| 2 | Look sheet first (Q18), ruled before screens; then boards, columns, cards, checklists, live updates on screen | — | look sheet; then the screens | **look sheet made (`look-sheet.html`), waiting for Chris Wells's ruling; no screen is built until then** |
| 3 | Trip view, offline ticks (Q8), phone install, Playwright journeys in CI (Q15) | — | trip view and install on a phone | not started |
| 4 | Today, cards-or-checklist per person, hide for me, done list, sharing label and "who sees what" page; Caddy guide in `docs/home-server.md` (Q13, Q16) | sharing pages, offline cache | everything, before the walkthrough | not started |
| — | Walkthrough and grocery run, on the home server (Q11) | — | Chris Wells runs it | not started |

## Standing rules for every M1 lead

- Every feature lands switched off (ADR-014) until Chris Wells approves its look at the stage's end (Q7).
- Gibson holds made-up data only; no agent touches the home server (Q11, P9).
- From the walkthrough on, every update keeps family data: a tested migration, never a new volume (Q14).
- Work on main (ADR-005). `scripts/check` must print no FAIL before a push; after a push, prove it with a fresh
  clone (`docs/rules/tool-traps.md`).
- At a stage's end: update this board and `STATUS.md`, write the next prompt, and stop for Chris Wells.

## Stage 1 notes (2026-11-30, lead Sonnet 5.5 at high effort)

Landed on main (`1effad3`; `scripts/check`: pytest 319, web 41, no FAIL). Everything is switched off:
`ERELONG_FEATURES` takes `boards`, `cards`, `today`, `password-reset` (`cards` needs `boards`; `today` needs
`cards`; the server will not start otherwise). To look at it on gibson, with made-up data only: set
`ERELONG_FEATURES=boards,cards,today,password-reset`, start the server, open `/docs`.

- **Opus 5.5 review** (class: security design): no high findings; three medium and two low, all proved and
  recorded in `STATUS.md` Log. Four are fixed with tests (`backend/tests/test_races.py`): F1 events went to the
  board's audience as first read, not as it is when sent; F3 a password change or sign-in already in flight could
  undo an adult's reset; F4 the recovery code could be spent twice by two requests together; F5 the recovery
  code never ran out (now one hour). F2 was ruled by Chris Wells: option (a) (below).
- **Ruled by Chris Wells, 2026-12-01 (F2): "let's go with a for password resets".** The question was: when an adult sets another member's password (ADR-018), the adult knows it and
  can sign in as that member later and read their private boards; nothing tells the member. Options: (a) leave it
  as ADR-018 says; (b) the reset clears the password and gives a one-time code the member uses to choose their own,
  so no adult ever knows it (the join-code machinery already does this); (c) a, plus a plain notice to the member
  that a reset happened. My recommendation had been (b). Ruled (a): ADR-018 stands as written, with no amendment; the adult who sets a
  password knows it. `password-reset` stays off like every M1 feature until its screen is approved (ADR-014).
- **Defaulted by the lead (veto any):** no board, card or column delete in M1 (hide for me and the done list
  tidy; "delete for everyone" and trash are later, v0.3 A7); every board gets columns To do, Doing, Done whatever
  its kind (the kind only sets the default view); a card is done exactly when it is in its board's done column
  (and done/reopen move it); Today shows dated cards soonest first, then undated newest first, hides cards or
  boards you hid, and "show more" is a bigger `limit`; the recovery code runs out after one hour; ETag/If-Match,
  Idempotency-Key and cursor paging are used only where needed (the done list pages; ticks set state) rather than
  on every endpoint; the per-person cards-or-checklist choice is stored per board (`PUT /boards/{id}/view`).
- **Not built, as planned:** presence and history (ADR-007), labels on screen (ADR-009), nudges (M2).
- **Left for stage 4's Opus review too:** nothing new from stage 1; PostgreSQL was not exercised (no docker for
  the reviewer or the tests; SQLite only).

## Log

- 2026-11-30: board made by the M1 bbq.
- 2026-11-30: stage 1 built and reviewed (lead Sonnet 5.5; four Sonnet builders; one Opus reviewer); waiting for Chris Wells to approve the API's shape on `/docs` and rule F2.
- 2026-12-01: Chris Wells looked at the API on `/docs` and ran the curl checks; ruled: "api approved". The vetoable defaults were not answered, so they stand as defaulted.
- 2026-12-01: Chris Wells ruled F2: "let's go with a for password resets" (ADR-018 unchanged).
- 2026-12-01: stage 2 started (lead Sonnet 5.5 at high effort; `scripts/check` matched HEAD: pytest 319, web 41). The look sheet is `docs/arcs/m1/look-sheet.html`, one file to open from disk; it asks six things to rule. Stopped there, as the prompt says.
