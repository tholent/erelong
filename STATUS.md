# STATUS — erelong

_Last updated: 2026-12-01_

The project's live state. Update it when work lands. Every claim cites at least one file that exists.

## Now

- **M0 is complete** (ruled by Chris Wells 2026-11-30: "go ahead and mark m0 complete"). It is built and green on
  main: backend, web app, Docker image (amd64 and arm64), CI, privacy guard (`backend/pyproject.toml`,
  `web/package.json`, `Dockerfile`, `.github/workflows/ci.yml`, `scripts/privacy_guard.py`). `scripts/check` runs
  every check and prints one line.
- Proof: a fresh clone of the remote at `0cc4ab8` gave a healthy `docker compose up` here; and Chris Wells ran it on
  gibson (the dev test host, also where the agent runs), reached it from another machine, saw the setup page and
  added himself and another adult (`docs/decisions/ADR-010-stack-and-milestones-after-interviews.md`, Amendment).
- Login code was reviewed twice by an Opus 5.5 worker; no high or medium findings are open
  (`backend/tests/test_hardening.py`).
- Work goes straight on main until v1.0.0 (`docs/decisions/ADR-005-work-on-main-below-v1.md`).

## Next

- M1 stage 1, the API, is built, reviewed and its shape approved by Chris Wells (2026-12-01, "api approved"), all switched off (`docs/arcs/m1/README.md`, "Stage 1 notes";
  `backend/src/erelong/api/boards.py`, `cards.py`, `checklists.py`, `today.py`). Stage 2 starts from
  `docs/arcs/m1/m1-PROMPT-2026-11-30-b.md` (F2 is ruled: option a, ADR-018 as written).
- M1 stage 2 is built and pushed, all switched off: the look (ADR-024), person colour and appearance API, board list,
  board and card page (`docs/arcs/m1/README.md`, *Stage 2 built*; `web/src/routes/boards/`; `backend/src/erelong/people.py`).
  Switches: `ERELONG_FEATURES=boards,cards,appearance`. Chris Wells looked and approved it (2026-12-01, "look approved") and ratified ADR-024. Stage 3 starts from
  `docs/arcs/m1/m1-PROMPT-2026-12-01.md`.
- M1 stage 3 is built and checked here, all switched off, pushed as `7ec6d8b` (the privacy guard stopped the first commit and passed on the retry; a fresh clone passed web check, 340 tests and the build). `scripts/check`: `CHECK ruff=pass format=pass mypy=pass pytest=pass:352 web-check=pass web-test=pass:340 build=pass e2e=pass:4`. New switches `trips`, `offline`, `install` (`docs/arcs/m1/README.md`, *Stage 3 notes*; `web/src/lib/trip/`, `web/src/lib/offline/`, `web/src/service-worker.ts`, `e2e/`). Stage 4 starts from `docs/arcs/m1/m1-PROMPT-2026-12-01-b.md`.
- M1 stage 3: Chris Wells looked and approved it (2026-12-01, "Look approved"); its switches stay off until the walkthrough.
- M1 stage 4 is built, reviewed by Opus 5.5 and pushed, all switched off: Today, cards or checklist, hide for me, the done list, "Who sees what", profile pictures and the Caddy guide (`docs/arcs/m1/README.md`, *Stage 4 notes*; `web/src/routes/today/`, `web/src/routes/sharing/`, `backend/src/erelong/pictures.py`, `docs/home-server.md`). `scripts/check`: `CHECK ruff=pass format=pass mypy=pass pytest=pass:388 web-check=pass web-test=pass:440 build=pass e2e=pass:4`. New switches `views`, `sharing`, `pictures`. The walkthrough checklist is `docs/arcs/m1/walkthrough-checklist.md`; no next lead prompt: the next step is Chris Wells's look, then the walkthrough on the home server.
- ADR-016 to ADR-023, from the M1 bbq, are ratified (`docs/decisions/INDEX.md`); stage 1 follows them. Q18's look sheet becomes an ADR once
  ruled at stage 2 (`docs/bbq/2026-11-30-m1.md`, ADR candidates).
- Tags: v0.1.0 when M1 is complete, v0.2.0 at M2, and so on; M0 is not tagged
  (`docs/decisions/ADR-013-publish-image-on-version-tags.md`, Amendment).

## Waiting on Chris Wells

- Look at stage 4 on gibson (made-up data only): `ERELONG_FEATURES=boards,cards,appearance,trips,offline,install,today,views,sharing,pictures`, then `backend/scripts/demo_seed.py`; say "look approved" or list changes (`docs/arcs/m1/walkthrough-checklist.md`, section 1).
- Follow the Caddy guide on the home server and say what is wrong in it (`docs/home-server.md`, "HTTPS with Caddy"); it has never been run.
- Give the meter reading for the stage 4 row (`docs/budget-calibration.md`); the start reading was 40%, with another session also using the meter.
- Say whether the web app needs a screen to change who can see a board (the API can; no screen does yet).
- Veto or accept the defaults the lead chose (`docs/arcs/m1/README.md`, "Stage 1 notes").

## Known debt

- Host names are still opt-in: with neither `ERELONG_DOMAIN` nor `ERELONG_ALLOWED_HOSTS` set, any host name is
  accepted and a warning is logged, so a rebinding attack stays possible until the home server sets its domain
  (`backend/src/erelong/config.py`; `docs/home-server.md`, settings table).
- The password reset and the recovery code are API only, with no page yet; `password-reset` is off until its
  screen is approved (`backend/src/erelong/api/household.py`, `backend/src/erelong/api/setup.py`).
- PostgreSQL has not been run against the M1 tables, migration 0003 or the races; tests ran on SQLite only
  (`backend/tests/test_database.py`, `backend/tests/test_migrations.py`).
- Passkeys come before v1.0.0 (`docs/decisions/ADR-010-stack-and-milestones-after-interviews.md`).
- A real mouse drag into the space under a column's cards was tried by Chris Wells and works (2026-12-01); no real finger drag, swipe or tick has been tried; stage 2 and 3 drove them with synthetic events and headless Chromium (`e2e/tests/`). The CI job `e2e` has not run on GitHub (`.github/workflows/ci.yml`).
- Offline start and home-screen install were proved on localhost only; a phone needs https, and stage 4's Caddy guide for it is written but has never been run (`docs/home-server.md`).
- Picture uploads have no throttle, and one allowed upload costs about 120 MB of memory for a moment (an unproven worry from the stage 4 review, `backend/src/erelong/pictures.py`).
- The two hardware craft rules were removed by hand inside the project-prep block, so a later project-prep run
  could put them back; check `AGENTS.md` after one (`docs/decisions/ADR-001-pitmaster-conventions.md`, Amendment).

## Log

- 2026-12-01: M1 stage 4 built by three workers (`7b72f00`), reviewed by an Opus 5.5 worker (class: security design). Each finding was proved with a failing test before it was fixed: **R1 (high)** signing out with no signal left the login alive on the server, so the next start with a signal was signed in as the same person (fixed: the phone remembers the owed sign-out and does it first when a signal returns; `web/src/lib/app.svelte.ts`, `web/src/lib/offline/leaving.test.ts`); **R3 (medium)** a saved copy of any age started the app with no signal, even after the member was removed (fixed: older than 30 days is deleted and not used); **R2 (low)** saved copies of a board a person lost sight of, and of its cards, stayed readable (fixed: a fresh board list or a 404 deletes them, `web/src/lib/offline/store.ts`); **P1 (low)** a picture upload racing a member's removal left the file behind and in every backup (fixed, `backend/src/erelong/api/pictures.py`, `backend/tests/test_pictures.py`). Access control for boards, cards, done list, hide, Today and live events was found sound. Unproven and left: upload memory, two tabs sending ticks as another member, PostgreSQL cascades. `scripts/check`: pytest 388, web 440, e2e 4.
- 2026-12-01: Chris Wells approved the stage 3 look ("Look approved"); stage 4 started (`scripts/check` matched HEAD: pytest 352, web 343, e2e 4); meter reading at start 40% (another session also uses it).
- 2026-12-01: M1 stage 3 built by four workers (`docs/arcs/m1/README.md`, *Stage 3 notes*); `scripts/check` green with `e2e=pass:4`; switches `trips`, `offline`, `install` added and pushed (`ae90051`); committed and pushed as `7ec6d8b` once the privacy guard passed; meter 20% to 22% (Chris Wells).
- 2026-12-01: Chris Wells filled in the private word list (6 entries, counted without reading it) and installed the privacy hook (`.git/hooks/pre-commit` exists; `docs/decisions/ADR-015-privacy-guard-before-commit.md`).
- 2026-12-01: Chris Wells moved the napkins folder to `docs/napkins/` (ADR-003 and ADR-015, Amendments); privacy hook, `.gitignore`, `AGENTS.md` updated; word list placeholder made, names left to him.
- 2026-12-01: Chris Wells approved the stage 2 screens ("look approved"), ratified ADR-024 and gave the meter reading (20%); stage 2 is complete (`docs/arcs/m1/README.md`).
- 2026-12-01: M1 stage 2 built and pushed (`0242dbc`): `scripts/check` pytest 349, web 234, no FAIL; seed script `backend/scripts/demo_seed.py`; ADR-024 built partial; stage 3 prompt written.
- 2026-12-01: Chris Wells: "look approved"; ADR-024 drafted with makeadr (proposed); stage 2 screens begin.
- 2026-12-01: Chris Wells ruled on the first look sheet (quoted in `docs/arcs/m1/README.md`, Stage 2 notes): customizable per person, pictures drawn but built in stage 4, swipe menu, light/dark/auto; second draft made and checked.
- 2026-12-01: M1 stage 2 started; look sheet written and checked in headless Chromium and jsdom (`docs/arcs/m1/look-sheet.html`); waiting for the ruling.
- 2026-12-01: Chris Wells approved the M1 API's shape after trying it on `/docs` and with curl ("api approved"); the vetoable defaults are still unanswered (`docs/arcs/m1/README.md`).
- 2026-12-01: Chris Wells ruled F2: "let's go with a for password resets"; ADR-018 stands as written (`docs/arcs/m1/README.md`, Stage 1 notes).
- 2026-11-30: M1 stage 1 built: boards, columns, cards (task, trip), checklists, assignees, due dates, labels
  stored, hide for me, done list, Today (ADR-023), id-only live events; allowed hosts from `ERELONG_DOMAIN`; an
  adult sets a member's password; `ERELONG_NEW_SETUP_CODE`; `erelong backup`; migration 0002 with an upgrade test.
  Opus 5.5 review: no high findings; F1, F3, F4, F5 fixed (`backend/tests/test_races.py`), F2 left to Chris Wells, then ruled option a on 2026-12-01.
- 2026-11-30: ADR-016 to ADR-023 drafted with makeadr from the M1 bbq and ratified by Chris Wells; ADR-018 amends ADR-012.
- 2026-11-30: M1 bbq (20 questions) planned M1 as an arc of four stages; board and first prompt in `docs/arcs/m1/`.
- 2026-11-30: Chris Wells ratified the ADR-012 amendment and ruled the pre-release version `0.0.0` until M1 is finished
  (`docs/decisions/ADR-013-publish-image-on-version-tags.md`, Amendment); the build now reports `0.0.0`.
- 2026-11-30: M0 marked complete by Chris Wells after his run on gibson; ADR-010, 012, 013, 014 and 015 amended
  (tag schedule v0.1.0 at M1; missing-list rule ruled; `built` set from the build).
- 2026-11-30: M0 built (lead Sonnet 5.5, login code reviewed by an Opus 5.5 worker); CI green; finish line proved
  here, waiting for the home server run (`docs/home-server.md`). A Python `lib/` ignore rule hid `web/src/lib` until a
  fresh clone failed in CI (`docs/rules/tool-traps.md`).
- 2026-11-30: family interviews folded into the v0.3 napkin, its open questions ruled; napkin bbq on it plans M0;
  stack review ruled (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`); ADR-006 to ADR-015 drafted and ratified; P9 and P10
  added to the doctrine (`AGENTS.md`).
- 2026-11-27: napkin bbq on the v0.2 design spec (`docs/bbq/2026-11-27-napkin-design-spec.md`); PR #1 merged;
  ADR-002 to ADR-005 drafted and ratified; ADR-001 amended (glossary added, `docs/glossary.md`; hardware craft rules off).
- 2026-11-27: prepared with project-prep; ADR-001 drafted with makeadr and ratified.

## How this file is kept

Live state stays here: what works now, what is next, and the top of the debt list. Every bullet under Now, Next
and Known debt cites at least one file that exists. Keep this file under 300 lines; the project-prep
skill's `scripts/status-check.py` checks both.
