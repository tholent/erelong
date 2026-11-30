# STATUS — erelong

_Last updated: 2026-11-30_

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

- M1 is planned (`docs/bbq/2026-11-30-m1.md`): four stages, API first, led by Sonnet 5.5 at high effort. Stage 1
  starts from `docs/arcs/m1/m1-PROMPT-2026-11-30.md`; the board is `docs/arcs/m1/README.md`.
- ADR-016 to ADR-023, drafted from the M1 bbq, wait for Chris Wells to ratify
  (`docs/decisions/INDEX.md`); ADR-018 and ADR-020 each carry an open ask. Q18's look sheet becomes an ADR once
  ruled at stage 2 (`docs/bbq/2026-11-30-m1.md`, ADR candidates).
- Chris Wells makes `napkins/private-words.txt`, then runs `cd backend && uv run pre-commit install` to switch the
  privacy hook on; its missing-list rule is ruled (`docs/decisions/ADR-015-privacy-guard-before-commit.md`, Amendment).
- Tags: v0.1.0 when M1 is complete, v0.2.0 at M2, and so on; M0 is not tagged
  (`docs/decisions/ADR-013-publish-image-on-version-tags.md`, Amendment).

## Waiting on Chris Wells

- Nothing is open on M0. The privacy hook still needs the word list and `pre-commit install` (above, Next).

## Known debt

- `ERELONG_ALLOWED_HOSTS` is opt-in, so a rebinding attack from a hostile web page is possible on a home network
  with no host names set (`docs/home-server.md`, "Before the family really uses it"; `backend/src/erelong/config.py`).
- No password reset for a forgotten password; the only way back is a new volume (`docs/home-server.md`, "If
  something is wrong").
- Passkeys come before v1.0.0 (`docs/decisions/ADR-010-stack-and-milestones-after-interviews.md`).
- No automated browser test of the pages yet; the web tests are component tests with a faked server
  (`web/src/routes/pages.test.ts`). The pages were looked at once in headless Chromium on 2026-11-30.
- The two hardware craft rules were removed by hand inside the project-prep block, so a later project-prep run
  could put them back; check `AGENTS.md` after one (`docs/decisions/ADR-001-pitmaster-conventions.md`, Amendment).

## Log

- 2026-11-30: ADR-016 to ADR-023 drafted with makeadr from the M1 bbq (proposed).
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
