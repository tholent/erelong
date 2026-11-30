# STATUS — erelong

_Last updated: 2026-11-30_

The project's live state. Update it when work lands. Every claim cites at least one file that exists.

## Now

- Design settled, nothing built: the stack and the build order are ruled in ADR-002 as amended by ADR-010
  (`docs/decisions/ADR-010-stack-and-milestones-after-interviews.md`), and the doctrine P1–P10 in ADR-004 and
  ADR-011 (`AGENTS.md`, Doctrine).
- The family interviews are done and the v0.3 napkin is the spec; M0 is planned, and waits on a final stack review
  (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q3, Q16, Q17).
- Work goes straight on main until v1.0.0 (`docs/decisions/ADR-005-work-on-main-below-v1.md`).
- The design spec lives in `napkins/`, out of git, since this repository is public (`.gitignore`,
  `docs/decisions/ADR-003-napkins-out-of-git.md`).

## Next

- Chris Wells installs Docker and Node 26, then M0 starts from the prompt in the record's Kickoff
  (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`; `docs/decisions/ADR-010-stack-and-milestones-after-interviews.md`).
- M0, led by Sonnet 5.5 at high effort, M0 only (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q2, Q6).

## Known debt

- Docker is not installed on the dev machine, and M0 needs it; Chris Wells installs it (measured 2026-11-30;
  `docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q7).
- Node on the dev machine is 20.19.2, past its end of life; Chris Wells updates it to Node 26 before M0
  (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Stack review, R4).
- The two hardware craft rules were removed by hand inside the project-prep block, so a later project-prep run
  could put them back; check `AGENTS.md` after one (`docs/decisions/ADR-001-pitmaster-conventions.md`, Amendment).

## Log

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
