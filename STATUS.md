# STATUS — erelong

_Last updated: 2026-11-30_

The project's live state. Update it when work lands. Every claim cites at least one file that exists.

## Now

- M0 is built and green on main: backend, web app, Docker image (amd64 and arm64), CI, privacy guard
  (`backend/pyproject.toml`, `web/package.json`, `Dockerfile`, `.github/workflows/ci.yml`,
  `scripts/privacy_guard.py`). One command runs every check and prints one line: `scripts/check`.
- Proven on this machine on 2026-11-30, from a fresh clone of the remote at `0cc4ab8`: `docker compose up` gives
  a healthy server whose `/healthz` reports that commit, a setup code in its log, and a rendered setup and
  sign-in page (`docker-compose.yml`, `docs/home-server.md`).
- Chris Wells's report, 2026-11-30, word for word: "I've run it locally on gibson and was able to connect to the
  service from another machine." Not yet stated: that gibson is the home server, and what the page showed
  (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q9, finish line).
- Login code was reviewed twice by an Opus 5.5 worker; no high or medium findings are open
  (`backend/tests/test_hardening.py`).
- Work goes straight on main until v1.0.0 (`docs/decisions/ADR-005-work-on-main-below-v1.md`).

## Next

- Chris Wells confirms gibson is the home server and that the setup or sign-in page showed; then M0 is done
  (`docs/home-server.md`).
- Chris Wells rules the privacy-guard question left open in ADR-015 (proposal below), then makes the word list
  and switches the hook on (`docs/decisions/ADR-015-privacy-guard-before-commit.md`).
- Chris Wells says when to tag v0.1.0, which publishes the image to ghcr.io; the package then needs making
  public on GitHub for the home server to pull it (`docs/decisions/ADR-013-publish-image-on-version-tags.md`).
- A fresh bbq plans M1 (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q6).

## Waiting on Chris Wells

- **ADR-015, left open: the hook with no word list.** Proposal: stop the commit when a `napkins/` folder exists but
  `napkins/private-words.txt` does not (this machine); warn and allow when there is no `napkins/` folder (an
  outside contributor). That is what `scripts/privacy_guard.py` does now.
- **Switching the hook on.** It is in `.pre-commit-config.yaml` but not installed in `.git/hooks`: with no list
  yet it would stop every commit on this machine. Make the list (one word or phrase a line), then
  `cd backend && uv run pre-commit install`.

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
