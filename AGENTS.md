# AGENTS.md — erelong

Read this first, every session. Every agent reads this file; `CLAUDE.md` points here.

## What this project is
A self-hosted, ADHD-friendly kanban planner for households, with weighted nudges instead of nagging.

## Doctrine
Weigh every option against these ten principles; the one that serves them best wins (ADR-004, ADR-011).
- P1 Visible, but limited: work stays on screen; a Today view shows only what matters now.
- P2 Signal, don't nag.
- P3 Everything goes both ways: anyone can nudge anyone.
- P4 Interruptions are rare: a strict notification budget; urgent alerts look different.
- P5 Reward right away: finishing a card gives an immediate, visible payoff.
- P6 Plans become actions: goals carry if-then plans.
- P7 Match certainty to time: detail for this week, broad themes for next year.
- P8 API-first: the project's own clients use only the public API.
- P9 No AI on family data, ever: no AI features, opt-in or not; no family data to an AI service, through the app
  or any integration; build and test only with made-up data.
- P10 It mustn't feel like an AI app: plain, calm wording; no sparkles or "smart" labels; a look of its own.

## Where things live
- `STATUS.md` — where we are right now. Short. Update it at the end of each session.
- `docs/decisions/` — decision records (ADRs), in ADR+; `INDEX.md` lists them.
- `docs/rules/` — the lists some rules below keep: `task-homes.md`, `hot-files.md`, `tool-traps.md`.
- `docs/glossary.md` — erelong's own terms, filed one at a time on Chris Wells's yes.
- `docs/bbq/` — question records (bbq). Family interview records never go here: they stay in `docs/napkins/`,
  which is out of git (ADR-003).
- `docs/arcs/<milestone>/` — a multi-session arc: its `README.md` board and each next lead's `<milestone>-PROMPT-<date>.md`.

## Ground rules
- The repository is the only shared memory between sessions, agents and accounts.
- Taste, naming and direction are Chris Wells's to rule. Agents propose; Chris Wells ratifies.
- Decisions: never edit a ruled decision's text. Add a dated amendment, or supersede it with a new one. Follow the
  active decision; superseded ones are history only.
- Work on a branch. Never push straight to the main branch without Chris Wells's approval.
  Until v1.0.0 (the M5 public release), that approval stands: work and push straight on main (ADR-005).
- Nothing from `docs/napkins/` is committed, and nothing personal from it enters this public repository (ADR-003).
- Keep `docs/` tidy: no loose dated files at its top level.

<!-- pitmaster rules: plan, run, check, records, plain, craft · catalogue 2026-10-23 · project-prep rewrites everything down to the end line -->
## Rules

### Plan and decide
- Say how big a job is before starting it; if it is weeks of sessions, say so.
- Write each ruling down word for word when it is made, and ask open questions again at the next session start.
- Never delete advice you withdrew; keep it, mark it withdrawn, and say why.
- Weigh each option by its lifetime cost (the gaps it leaves and the rework it causes), not today's; when the bigger option closes more gaps, recommend it.
- Say up front which options combine and which conflict; when the owner picks "1 + 3", build the merge and say what was kept from each.
- Price each option against the project's doctrine (its rule for choosing), if it has one.

### Run and delegate
- For a delegated landing, show every precondition met.
- Before an action, say whether it can be undone and how; if it cannot, say it is one-way.
- Say so out loud the moment the work grows past what was asked.
- When a worker refuses or fails a brief, check the brief before blaming the worker.
- Start long jobs detached, and judge them by their log, never by what the launcher returned.
- Give every scheduled task one home account, written in `docs/rules/task-homes.md`; check that list before making or moving one.

### Check and review
- Report a number as the command that produces it; for "not found", name every file searched.
- Test what this session can actually do (build, run, push, reach the network) instead of assuming; date the result.

### Records and repository
- After any copy, sync or upload, prove the content arrived (a checksum, or one changed line found at the destination).
- Leave each file in `docs/rules/hot-files.md` to its named writer: check that list before editing, and leave that writer a note of what should change instead.
- Never merge a generated file; regenerate it last.
- When a tool sets a trap, add it, with what to do instead, to `docs/rules/tool-traps.md`; read that list once each session before using the tools.
- Before a session ends, say in one line if it left work uncommitted or unpushed, or one of the user's questions unanswered.

### Plain words
- When asked about a term, explain it the way this project uses it first; give a general meaning only if the project does not use it, and say so.
- Write for a reader who is not a programmer: plain words, a short bracket for any hard word, never "simply" or "obviously".
- Offer once to file a new term in the glossary, and write it only on a yes.
- While explaining a term, never run a command that changes anything; show it instead, or ask first and run only a look-only one.

### Engineering craft
- At the start of every session, prove the build on disk matches HEAD.
- Make tests read one structured line, not prose.
- When only comments change, check the built files are byte-identical.
- Turn a future danger into a build error wherever you can.
- Land a new feature switched off behind a flag, tested, until the owner approves how it looks.
<!-- pitmaster rules: end -->
