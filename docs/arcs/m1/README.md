# M1 arc — board

The plan is `docs/bbq/2026-11-30-m1.md`; its rules are cited below by question (Q1–Q20). Scope: ADR-010, **M1**.
Done when the family has had the walkthrough and done a real grocery run, and Chris Wells marks M1 complete.

Each lead reads this board first, works one stage (or part of one), updates its row, and writes the next lead's
prompt here as `m1-PROMPT-<date>.md`.

| stage | what | Opus review | Chris Wells looks | state |
|---|---|---|---|---|
| 1 | The whole M1 API with tests: boards (three visibilities), columns, cards (task, trip), checklists, assignees, due dates, labels stored, hide for me, done list, Today's order (Q9), live-update events; allowed hosts from the domain, adult password reset (Q19); `backup` command (Q14) | visibility on every endpoint and the event stream; password reset | the API's shape on `/docs` | **built and reviewed; API shape approved by Chris Wells 2026-12-01; F2 and the defaults still open** (switches off; see Stage 1 notes) |
| 2 | Look sheet first (Q18), ruled before screens; then boards, columns, cards, checklists, live updates on screen | — | look sheet; then the screens | **built (`0242dbc`); look sheet and screens approved by Chris Wells 2026-12-01; ADR-024 ratified** (switches off; see Stage 2 notes) |
| 3 | Trip view, offline ticks (Q8), phone install, Playwright journeys in CI (Q15) | — | trip view and install on a phone | **built (`7ec6d8b`); look approved by Chris Wells 2026-12-01 ("Look approved")** (switches off; see Stage 3 notes) |
| 4 | Today, cards-or-checklist per person, hide for me, done list, sharing label and "who sees what" page; Caddy guide in `docs/home-server.md` (Q13, Q16) | sharing pages, offline cache | everything, before the walkthrough | **built and reviewed; waiting for Chris Wells's look** (switches off; see Stage 4 notes) |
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

## Stage 2 notes (2026-12-01, lead Sonnet 5.5 at high effort)

The look sheet is `look-sheet.html` here (one file, opens from disk, made-up names). First draft rulings, written word
for word as Chris Wells gave them on 2026-12-01:

> 1. the palette looks great. can we make it customizable?
> 2. the circle looks good as is and the initials could be a thumbnail/profile pic instead. if no profile pic, then initial and color
> 3. looks good as is
> 4. as drawn, moving from one column to the next should be on a swipe menu for the card
> 5. yes
> 6. let's include an override (dark/light/auto)

Then asked three questions (each lead recommendation taken): customizing: **per person, presets + accent** (the other
options were any colour; household-wide; household default plus override); pictures: **draw both, build coloured
initial now, pictures in stage 4**; person colour: **given automatically, the person can change it**.

What the second draft draws from them: looks Paper (today's), Stone, Plain; accents Green, Blue, Plum, Graphite
(amber and red are left out, they mean "soon" and "late"); light/dark/auto; eight person colours; the picture; a
swipe menu on the phone card (two buttons, "Move to Doing" and "Move to Done", with a three-dots button for anyone who
cannot swipe). Contrast checked by script: all text in all 24 look×accent×mode combinations is 4.5 to 1 or better
(lowest 4.65), and the eight person colours 7.0 or better. Free colour choice was left out on purpose.

**Scope this adds to stage 2 (said out loud, since the prompt planned screens only):**
- A small API addition: each member gets `appearance` (look, accent, mode) and a person colour (assigned from the
  eight when they join, no two alike in a household while there are fewer than nine; changeable). That is a
  migration (0003) with an upgrade test, endpoints under the public API, tests, and a switch (ADR-014). The light/dark
  choice is also kept on the device so the sign-in page honours it. About one more builder.
- An account page section "How erelong looks".
- Pictures (profile pictures) are **stage 4**, not stage 2: they need an upload API, storage in the data volume and
  in `erelong backup`, size and type limits, and a security look. Nothing on screen changes when they arrive.

**Lead's reading (not answered; "look approved" followed, so it stands, written into ADR-024):** ruling 4 ("moving ... should be on a swipe menu") is read as the phone layout, where it
replaces dragging between columns; on a wide screen dragging stays. Asked on the sheet: did he mean swipe menu
everywhere, no dragging?

### Stage 2 built (lead Sonnet 5.5 at high effort; four Sonnet 5.5 builders at high effort; no Opus review, as planned)

Landed on main (`5c67542` foundation, `0242dbc` screens; `scripts/check`: pytest 349, web 234, no FAIL).
All switched off: `ERELONG_FEATURES` takes the new `appearance` (nothing needed) beside `boards`, `cards`.

- **Backend:** each member has a person colour (assigned from the eight when added or at setup, least-used when all
  are taken) and a private appearance (look, accent, mode); `PUT /auth/me/appearance` and `PUT /auth/me/color`;
  migration 0003 with an upgrade test that keeps shares and sign-ins (`backend/tests/test_migrations.py`).
- **Web foundation:** the tokens of ADR-024 in `web/src/app.css`, generated from `web/src/lib/look.ts` (`npm run look`);
  a test fails the build if the CSS drifts from the table or any text pair drops under 4.5 to 1; light/dark/auto
  (kept on the device so sign-in honours it); `Avatar`; the API client for boards, columns, cards and checklist
  items; the account page "How erelong looks".
- **Screens:** `/boards` (list, who-can-see label, new board, hide for me), `/boards/<id>` (columns; drag on wide
  screens; the Move menu everywhere; phone tabs and the swipe menu; the quiet payoff line; live refetch; checklist view;
  edit columns for an adult or the owner), `/boards/<id>/cards/<id>` (title, description, assignees, due date in the
  person's own time zone, checklist with drag and up/down buttons, move to column, hide for me). The due chip's
  wording is shared (`web/src/lib/card/due.ts`).
- **Decisions the builders made (veto any):** "edit columns" shows only to an adult or the board's owner though the API
  lets anyone who sees the board do it; the done column is filled from the done list (up to 100 on the board, 500 for
  the count on the card page), so with more the board says "Done." with no count; a date with no time means 23:59 on
  the person's clock; a person who cannot see a board cannot be assigned; the first paint sets only light/dark, so a
  non-default look or accent may flash paper and green for a moment after load.
- **Not built, as planned or by scope:** trip cards behave as plain checklists here (stage 3; `POST /cards/{id}/next-trip`
  is not in `api.ts` yet), no offline (stage 3), no Today screen and no done-list page (stage 4), profile pictures (stage 4).
- **Not tried by hand:** a real mouse or finger drag and a real finger swipe (both were driven with synthetic events in
  headless Chromium); PostgreSQL against migration 0003.

**What to open on gibson** (made-up data only): `cd web && npm run build`, then in `backend/`:
`ERELONG_DATA_DIR=/tmp/erelong-demo ERELONG_COOKIE_SECURE=false ERELONG_FEATURES=boards,cards,appearance ERELONG_WEB_DIR=../web/build uv run erelong serve`;
read the setup code in its log; in another terminal `uv run python scripts/demo_seed.py --code <that code>`; open
`http://gibson:8000`, sign in as Robin with the password the script prints. Try it on a phone too.

## Stage 3 notes (2026-12-01, lead Sonnet 5.5 at high effort)

Four Sonnet 5.5 builders at high effort (trip view; install and service worker; Playwright and CI; offline), no Opus
review, as planned. `scripts/check` before the stage: pytest 350 (the prompt expected 349), web 234. After:
`CHECK ruff=pass format=pass mypy=pass pytest=pass:352 web-check=pass web-test=pass:340 build=pass e2e=pass:4`.
Three new switches, all off: `trips` (the trip view and "Add a trip"), `offline` (saved copy and waiting ticks) and
`install` (manifest, icons, home-screen steps on the account page). The service worker is registered when `install` or
`offline` is on. `trips` and `offline` need `cards`.

- **Trip view** (`web/src/lib/trip/TripView.svelte`): rows 3.5rem tall, ticked items drop to "In the basket (n)", an
  add field and "Start the next trip" at the bottom (carries the unticked items; `POST /cards/{id}/next-trip`).
  The tile shows a "Trip" chip and "n of m ticked". "Add a trip" sits beside "Add a card". Demo seed has "Saturday shop".
- **Offline** (`web/src/lib/offline/`): the app keeps a small copy in IndexedDB (10 boards, 30 cards, one member), reads
  through it only when there is no signal, and queues ticks (one per item, the state it sets). A banner says "No
  signal. You can still tick items on a trip." and "n waiting to send". Only ticks wait; every other change says it
  cannot reach the server.
- **Install** (`web/src/service-worker.ts`, `web/src/lib/sw-rules.ts`, `web/static/manifest.webmanifest`,
  `web/static/icons/`): the worker caches only the app's own files and never touches `/api`; no `skipWaiting`, so an
  update takes effect after every erelong window is closed. SvelteKit 3 has no `$service-worker` (tool-traps).
- **Browser tests** (`e2e/`, `scripts/e2e`, CI job `e2e`): four journeys passed here against the local server
  and a built image. The CI job is written, not run on GitHub.

**Decisions the builders and lead made (veto any):** only ticks queue offline; a stored copy is never used for a 401 or
404; an expired login keeps the waiting ticks for the same member and a different member clears everything; the trip page
edits its items inside the trip list ("Edit list" swaps in the ordinary checklist; no second list below, ruled "1" by Chris Wells after his question); the banner repeats nowhere on
the card page (the count is in the banner only); the CI `publish` job does not wait for `e2e`.

**Important for the phone:** a service worker and home-screen install need an https address or `localhost`. On plain
`http://gibson:8000` a phone gets neither, and offline start does not work. Stage 4's Caddy guide fixes it for real; to
try it sooner, open the app through an https tunnel or Chrome's "treat insecure origin as secure" flag for that one host.
The saved copy (IndexedDB) and the tick queue do work on plain http while the page stays open.

**Not tried:** a real phone; the slow-network fallback of the worker (4 seconds); a worker update; the banner in a
real browser with no signal beyond what the e2e journey shows; PostgreSQL (still SQLite only).

**Left for stage 4's Opus review:** the saved copy on the phone (what it holds, when it is cleared, the kept queue after
an expired login), the service worker's rules, and the shared-phone case.

## Stage 4 notes (2026-12-01, lead Sonnet 5.5 at high effort)

Three Sonnet 5.5 builders at high effort (Today with its saved copy; board screens; profile pictures), one Opus 5.5
review (class: security design); the Caddy guide the lead wrote. `scripts/check` before the stage: pytest 352, web 343,
e2e 4. After: `CHECK ruff=pass format=pass mypy=pass pytest=pass:388 web-check=pass web-test=pass:440 build=pass e2e=pass:4`.
Built as `7b72f00`, review fixes after it. Three new switches, all off: `views` (needs `cards`), `sharing` (needs
`boards`), `pictures`; Today is the existing `today`. Turn on for the look:
`ERELONG_FEATURES=boards,cards,appearance,trips,offline,install,today,views,sharing,pictures`.

- **Today** (`web/src/routes/today/`, `web/src/lib/today/`): the server's order is kept; 7 rows, "Show more" adds 7 (cap 100);
  "Overdue" in words with the date; saved copy kept as one entry and used only with no signal; "n of m ticked" counts
  ticks still waiting. The home page links it. Demo seed gives Robin nine cards.
- **Cards or checklist, hide for me, done list** (`views`): the checklist view lists open cards (column order, one big tick
  each) with a link to the done list; "Use the board's own view"; "Show cards I hid"; the done list pages 25 at a
  time and moves a card back to open. The stage 2 radio and hide buttons stay as they were with the switch off.
- **Who sees what** (`sharing`): `/sharing`, one section per board: the label, then everyone who can see it with the
  owner marked. Linked from the home page, the board list and the board page.
- **Profile pictures** (`pictures`): `PUT/GET/DELETE /api/v1/members/{id}/picture`. Only you change your own; anyone in the
  household who is signed in may look. Stored as 256 square WebP in `<data>/pictures/` (0700/0600), re-encoded so
  camera data and location are gone, 1 MiB limit, 16 megapixel cap; the database holds one new column
  (migration 0004). `erelong backup` copies the pictures beside the database. Avatars show the picture wherever a
  person's circle is drawn; the phone shrinks a big photo before sending.
- **Caddy guide** (`docs/home-server.md`, "HTTPS with Caddy"): written, **not run** (no agent can reach the home server; the
  image's own notes were not readable). It says to follow the image's notes for the certificate.

**Opus 5.5 review** (sharing pages; pictures; the saved copy, queue and worker): access control for boards, cards, the done
list, hide, Today and live events found sound and unchanged since stage 1. Four findings, each proved with a failing
test first and fixed with a regression test (`web/src/lib/offline/leaving.test.ts`, `backend/tests/test_pictures.py`):
R1 (high) signing out with no signal left the login alive, so the next start was signed in as the same person; R3
(medium) a saved copy of any age started the app with no signal; R2 (low) saved copies of a board you lost sight of
stayed readable; P1 (low) a picture upload racing a member's removal left the file behind. Details in `STATUS.md`, Log.
Unproven, not acted on: memory of one allowed upload (about 120 MB peak), two tabs sending ticks as another
member, an in-flight read across a change of member, PostgreSQL cascades.

**Decisions the builders and lead made (veto any):** new switches `views`, `sharing`, `pictures`; a saved copy older
than 30 days does not start the app (the default login length; if `ERELONG_SESSION_DAYS` is shorter the copy outlives
the login for up to that difference); a sign-out made with no signal is finished when the signal returns, and nothing
tells the person; pictures: only you change your own (adults too), always 256 square WebP, a big photo shrinks in the
browser before sending, no upload throttle; Today shows "Overdue" from the phone's clock; the checklist view drops done
cards; the sharing page lists hidden boards too; no screen changes who can see a board (the API can; the web app has
no such screen: say if you want one); the CI `publish` job still does not wait for `e2e`.

**Not tried:** a real phone, finger or photo; the Caddy guide; the service worker's update; PostgreSQL (SQLite only,
migrations 0001 to 0004); the CI `e2e` job on GitHub; no new Playwright journey for Today or pictures.

The walkthrough checklist is `docs/arcs/m1/walkthrough-checklist.md`.

## Log

- 2026-11-30: board made by the M1 bbq.
- 2026-11-30: stage 1 built and reviewed (lead Sonnet 5.5; four Sonnet builders; one Opus reviewer); waiting for Chris Wells to approve the API's shape on `/docs` and rule F2.
- 2026-12-01: Chris Wells looked at the API on `/docs` and ran the curl checks; ruled: "api approved". The vetoable defaults were not answered, so they stand as defaulted.
- 2026-12-01: Chris Wells ruled F2: "let's go with a for password resets" (ADR-018 unchanged).
- 2026-12-01: stage 2 started (lead Sonnet 5.5 at high effort; `scripts/check` matched HEAD: pytest 319, web 41). The look sheet is `docs/arcs/m1/look-sheet.html`, one file to open from disk; it asks six things to rule. Stopped there, as the prompt says.
- 2026-12-01: Chris Wells answered the first look sheet (six rulings, quoted in Stage 2 notes) and three questions; the sheet was redrawn (second draft) and waits for "look approved", the looks and accents, and the swipe reading.
- 2026-12-01: Chris Wells: "look approved". The look is ADR-024 (light route), proposed, awaiting his ratification. The swipe question stayed unanswered; the lead's reading stands.
- 2026-12-01: stage 2 built: person colour and appearance API, the look in code, board list, board and card page, all switched off; waiting for Chris Wells's look at the screens.
- 2026-12-01: Chris Wells looked at the stage 2 screens: "look approved"; ratified ADR-024 ("ratified"). The builders' defaults were not vetoed, so they stand. Meter reading "current meter is 20%" (recorded in `docs/budget-calibration.md`). Stage 2 is complete; the switches stay off until he turns them on for the walkthrough.
- 2026-12-01: stage 3 started (lead Sonnet 5.5 at high effort; `scripts/check` matched HEAD: pytest 350, web 234). Built by four workers; all switched off.
- 2026-12-01: stage 3 committed and pushed as `7ec6d8b` after the privacy guard passed on a retry; fresh clone: web check 0 errors, 340 tests, build ok. Meter 20% to 22% (Chris Wells).
- 2026-12-01: Chris Wells asked why the trip page listed the items twice; ruled option 1: an "Edit list" mode inside the trip list (rename, move, remove), and no second checklist below. Built; `scripts/check` web 342, e2e 4.
- 2026-12-01: Chris Wells: when dragging a card to a board the target drop zone should include a zone beneath the existing cards. Built: the whole column takes the drop (the space under the cards means last), and a held card makes each column at least 14rem tall (`web/src/lib/board/BoardView.svelte`; test in `web/src/routes/boards/boards.test.ts`). Not tried with a real mouse.
- 2026-12-01: Chris Wells tried the column drop zone with a real mouse: "it works well". Closed.
- 2026-12-01: Chris Wells: "Look approved" (stage 3). Stage 4 started (lead Sonnet 5.5 at high effort; `scripts/check` matched HEAD: pytest 352, web 343, e2e 4). Meter reading at start: 40% (Chris Wells: "40% usage, though I am using another session").
- 2026-12-01: stage 4 built by three workers and committed as `7b72f00`; Opus 5.5 review found R1, R3, R2, P1 (all proved, all fixed with tests); `scripts/check` pytest 388, web 440, e2e 4. Waiting for Chris Wells's look at everything, then the walkthrough.
- 2026-12-01: meter at the end of stage 4: 45% (Chris Wells), against 40% at the start; another session also uses the meter. Recorded in `docs/budget-calibration.md`.
