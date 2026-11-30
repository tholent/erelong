# erelong

A self-hosted, ADHD-friendly kanban planner for households, with weighted nudges instead of nagging.

**Status:** milestone M0 (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`): you can start it, set up a household, sign
in, and add the family. Boards and nudges come in the next milestones. See `STATUS.md`.

- Run it on a home server: `docs/home-server.md`.
- Decisions and doctrine: `docs/decisions/`, `AGENTS.md`.
- Build it: `backend/` (Python, FastAPI) and `web/` (SvelteKit). `scripts/check` runs every check and prints one line.
- The API is published at `/api/v1/openapi.json`, with interactive docs at `/docs`, once it is running.

Licensed under Apache-2.0.
