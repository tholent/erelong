# M1 walkthrough checklist

For Chris Wells, on the real household's own copy on the home server (ADR-016). Made-up data stays on gibson; never
mix the two (Q11). No agent can reach the home server, so every line here is yours to tick, and anything that does not
work the way a line says is a note for the next session.

Where a line names a switch, it works only once that switch is in `ERELONG_FEATURES` (see `docs/home-server.md`,
settings table). Turn them on one group at a time, look, and say "look approved" or list what to change (Q7).

## 0. Before you start

- [ ] Run `docker compose exec erelong erelong backup` and keep the file somewhere other than the server (ADR-017).
- [ ] Follow "HTTPS with Caddy" in `docs/home-server.md`. Note every step that was wrong or unclear: the guide has never been run.
- [ ] `https://<your name>/healthz` shows the version and commit, with no certificate warning, on a phone on the home Wi-Fi.
- [ ] Set `ERELONG_DOMAIN` and `ERELONG_TRUSTED_PROXIES`; the plain port is closed.

## 1. Look at gibson first (made-up data)

`make demo` from the repo root: it builds the web app if needed, starts the server with every switch on, and fills it
with the made-up household. Open `http://gibson:8000`, sign in as Robin (the password is printed). `make stop` ends it,
`make run` runs the server in the front with the data kept in `.dev/`, `make help` lists the rest.

- [ ] **Today** (`today`): Home, "Today". Overdue cards lead, then due, then undated newest; seven shown, "Show more" adds seven.
- [ ] **Cards or checklist** (`views`): on a board, switch Cards / Checklist; the choice holds after reload and on a second device. "Use the board's own view" goes back.
- [ ] **Hide for me** (`views`): hide a board, a card; the confirmation says only you stop seeing it; the other person (second browser) still sees it.
- [ ] **Done list** (`views`): finish two cards; "Done list" shows them newest first; "Move back to open" works; "Show older" appears only past 25.
- [ ] **Who sees what** (`sharing`): Home, "Who sees what". A private board of someone else is never there. Share a board with one person and see their name appear.
- [ ] **Pictures** (`pictures`): account page, "Your picture": choose a photo from the phone's camera roll; it shows beside your name on cards, Today and the sharing page. Remove it; the initial returns.
- [ ] Nothing here sounds like an AI app, or nags (P2, P10). Note any wording to change.

## 2. The phone, over https

- [ ] Open the https address, sign in, add it to the home screen ("On your phone" on the account page has the steps).
- [ ] Open a trip card with signal, then airplane mode: close the app, open it from the home screen. It opens and says "No signal".
- [ ] Tick three items. The banner says three are waiting. Signal back: it says they were sent; a second phone shows the ticks within a couple of seconds.
- [ ] Today with no signal shows the last list and says when it was saved.
- [ ] Sign out with no signal, then turn the signal on and open erelong: you are signed out (not signed back in).
- [ ] Try a real finger: drag a card between columns, swipe a card to move it, tick a row. Nothing of this has been tried with a finger yet.

## 3. The household

- [ ] Add the others (join codes); each chooses their own password.
- [ ] Each person sets their own look and colour on the account page.
- [ ] Make one board each way: everyone, private, shared with two people. Check from another person's phone that private is private.

## 4. The grocery run (the thing M1 is for, ADR-010)

- [ ] Make a trip card "Saturday shop" with the real list; tick it in the shop; "Start the next trip" carries what was left.
- [ ] Say what was in the way. When the family has done a real grocery run and you say so, M1 is complete and `v0.1.0` is tagged (ADR-013, Amendment).

## What was never tried (so look for it)

PostgreSQL; a real phone, finger or camera photo; the service worker's update; the CI `e2e` job on GitHub; the Caddy guide.
