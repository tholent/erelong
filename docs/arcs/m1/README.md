# M1 arc — board

The plan is `docs/bbq/2026-11-30-m1.md`; its rules are cited below by question (Q1–Q20). Scope: ADR-010, **M1**.
Done when the family has had the walkthrough and done a real grocery run, and Chris Wells marks M1 complete.

Each lead reads this board first, works one stage (or part of one), updates its row, and writes the next lead's
prompt here as `m1-PROMPT-<date>.md`.

| stage | what | Opus review | Chris Wells looks | state |
|---|---|---|---|---|
| 1 | The whole M1 API with tests: boards (three visibilities), columns, cards (task, trip), checklists, assignees, due dates, labels stored, hide for me, done list, Today's order (Q9), live-update events; allowed hosts from the domain, adult password reset (Q19); `backup` command (Q14) | visibility on every endpoint and the event stream; password reset | the API's shape on `/docs` | not started |
| 2 | Look sheet first (Q18), ruled before screens; then boards, columns, cards, checklists, live updates on screen | — | look sheet; then the screens | not started |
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

## Log

- 2026-11-30: board made by the M1 bbq.
