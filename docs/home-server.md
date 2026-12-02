# Running erelong on the home server

This is how to start erelong on a home server or NAS, and what to look for. It needs
[Docker](https://docs.docker.com/engine/install/) with Docker Compose. It works the same on an Intel/AMD
machine or an ARM one.

## Start it

1. Get the project onto the server: `git clone https://github.com/tholent/erelong.git`, then `cd erelong`.
2. Start it: `docker compose up`.
   - The first time, Docker builds erelong on the server. This takes a few minutes.
   - Once a version of erelong is published (the project tags a version), the same command downloads it instead.
3. Wait for a line that says **erelong has no household yet**, followed by a **setup code** such as `7QMW-X2K9-PD4T`.
   This is the one-time code that lets you set the household up. Only someone who can read the server's log can
   see it. (If you started it in the background with `docker compose up -d`, show the log with
   `docker compose logs erelong`.)
4. On any device on the home network, open `http://<the server's address>:8000`. You see the setup page.
   Enter the code, a name for the household, your name, and a password (at least 10 characters).
5. You are signed in. Add the others from the home page: each person gets a **join code** to open on their own
   device. They choose their own password, so nobody else ever knows it.

To stop it, press Ctrl-C (or `docker compose down`). Everything is kept in a Docker volume called `erelong-data`,
so it is still there next time. `docker compose down -v` deletes it.

## What it should show

- The page at `http://<the server's address>:8000` is a sign-in page (or the setup page the first time).
- `http://<the server's address>:8000/healthz` shows the version and the commit it was built from, for example
  `{"status":"ok","version":"0.0.0","commit":"…"}`. The commit should match the one you cloned
  (`git rev-parse HEAD`) when you built it with `GIT_COMMIT=$(git rev-parse HEAD) docker compose up --build`.

## Before the family really uses it

- **HTTPS.** Phones will not install erelong as an app, keep it working with no signal, or run its notifications
  later, over plain `http`. See "HTTPS with Caddy" below: it puts erelong behind Caddy with a real certificate on
  your own domain, on your home network only.
- **Port.** Change `ERELONG_PORT` if 8000 is taken.
- **Only your own network.** Do not open the port to the internet without HTTPS in front of it. Set
  `ERELONG_DOMAIN` to the one name your family uses for erelong (for example `erelong.home.example`, just the
  name: no `https://`, no slash, no port). erelong then answers only to that name, so a web page on another site
  cannot trick a device on your network into talking to it under some other name. Without it, erelong answers to
  any name and says so in its log.
- **Backups.** See "Backups" below.

## HTTPS with Caddy

**Why.** A phone only installs erelong to its home screen, and only opens it with no signal, when the address is
`https://` (or `localhost`). Over `http://<the server's address>:8000` the lists still work while the phone has a
signal, but the "No signal" parts of the app do not. This is ADR-020.

**What it is.** erelong sits behind Caddy, run from the image `ghcr.io/tholent/caddyjack`, with a real certificate for
a name on your own domain, for example `erelong.home.example`. The certificate comes from your own internal process,
so nothing is opened to the internet: the name works on your home network only. A VPN for use away from home comes
later and is not part of this guide. Until then, away from home the app works only from what the phone has kept.

**Not tried by the project.** No agent can reach your home server (ADR-016), and the source of the Caddy image was not
readable when this was written, so the steps below are the plain shape of it, not a recipe that has been run. Where it
says to follow the image's own notes, do that. If something here is wrong for the image, say so and the guide is
corrected.

1. **A name.** Make a name on your domain (say `erelong.home.example`) that points at the home server's address on
   your home network. It must not be reachable from the internet.
2. **Caddy.** Run `ghcr.io/tholent/caddyjack` on the same Docker network as erelong, and follow that image's own notes
   for getting the certificate for your name. Tell it to send everything for your name to erelong, on port 8000
   inside the network. In Caddy's own words that is one site:

   ```
   erelong.home.example {
       reverse_proxy erelong:8000 {
           flush_interval -1
       }
   }
   ```

   `flush_interval -1` sends live updates (a tick showing on the other phone) the moment they happen, instead of
   holding them back. If the image takes its site list some other way, the three facts are the same: your name, the
   address `erelong:8000`, and no waiting on the live updates.
3. **Tell erelong about Caddy.** In `docker-compose.yml`, or in the `.env` file next to it:
   - `ERELONG_DOMAIN=erelong.home.example`: erelong then answers to that name only (this closes the host-name gap
     in STATUS, Known debt).
   - `ERELONG_TRUSTED_PROXIES=` Caddy's address on the Docker network, or the network's range
     (`docker network inspect <the network>` shows it, for example `172.18.0.0/16`). Without it every visitor looks
     like Caddy, and one person's wrong guesses can lock the whole household out for a while.
   - Leave `ERELONG_COOKIE_SECURE` at `auto`: the sign-in cookie is then marked Secure when the visit is over HTTPS.
4. **Close the plain port.** In `docker-compose.yml` change the erelong port line to `"127.0.0.1:8000:8000"` (or remove
   it, if Caddy reaches erelong over the Docker network), so the only way in is through Caddy.
5. **Check it.** From a phone on the home network, open `https://erelong.home.example/healthz`. It should show the
   version and commit with no certificate warning. Then sign in, open the account page, and under "On your phone"
   use the steps for your phone to add erelong to the home screen.
6. **Check it works with no signal.** Open a trip card with the phone's signal on, turn on airplane mode, close erelong
   and open it again from the home screen: it should open, say "No signal", and let you tick items. Turn the signal
   back on: the banner says the ticks are sent.

**If the certificate is wrong or the name does not open.** Test from another device on the home network first; a name
that only your server knows about fails on phones using a different resolver (some phones use their own private DNS).
Turn that off for the home Wi-Fi, or make the home router's DNS answer for the name.

**Updating erelong later.** Updates keep your data: every release ships a tested database migration, and
`erelong backup` (see "Backups") is the thing to run first (ADR-017). Never start a new volume to fix a problem.

## Settings

All are environment variables, set in `docker-compose.yml`.

| Setting | What it does | Default |
|---|---|---|
| `ERELONG_TRUSTED_PROXIES` | Addresses of reverse proxies whose forwarded headers are believed | `127.0.0.1` |
| `ERELONG_COOKIE_SECURE` | `auto` marks the sign-in cookie Secure when the visit is over HTTPS; `true` always; `false` never | `auto` |
| `ERELONG_DOMAIN` | The one host name your family reaches erelong by, for example `erelong.home.example` (the name only). The server then answers to that name, plus `localhost` and `127.0.0.1` for its own health check | empty (any name) |
| `ERELONG_ALLOWED_HOSTS` | Host names the server answers to, comma-separated, written out in full. When set, it is used instead of `ERELONG_DOMAIN` (the domain is not added to it); leave it empty to use `ERELONG_DOMAIN` | empty |
| `ERELONG_NEW_SETUP_CODE` | Set to `true` for one start to get a new setup code in the log, when no adult can sign in (see "If something is wrong"). Remove it afterwards | off |
| `ERELONG_TRUSTED_ORIGINS` | Extra origins allowed to make changes, for unusual proxy set-ups | empty |
| `ERELONG_FEATURES` | Feature switches that are on, comma-separated: `boards`, `cards`, `today`, `password-reset`, `appearance` (each person's look and colour), `trips` (the shopping-run view), `offline` (trip cards and boards with no signal), `install` (a home-screen icon; needs HTTPS), `views` (choose cards or checklist, hide for yourself, the done list), `sharing` (the "who sees what" page) and `pictures` (profile pictures). `cards` needs `boards`; `today`, `trips`, `offline` and `views` need `cards`; `sharing` needs `boards` | none |
| `DATABASE_URL` | Use PostgreSQL instead of the built-in SQLite file, for example `postgresql://user:pass@host/erelong` | SQLite in `/data` |

## If something is wrong

- *The setup page says the code is not right.* Copy it again from the log; case and dashes do not matter. If you
  restarted the server before finishing setup, it printed a new code: use the latest.
- *"Too many tries".* Wait the number of minutes it says. Each name and each device has its own count.
- *Someone forgot their password.* Ask an adult. An adult can set a new password for any other member, adults
  included, and that person's other sign-ins end. (This is behind the `password-reset` switch until it is
  switched on; the screen for it comes in a later stage.)
- *No adult can sign in* (for example, the only adult forgot their password). Do not remove the volume: that
  deletes the family's lists. Instead:
  1. Stop erelong, then start it once with `ERELONG_NEW_SETUP_CODE=true` in `docker-compose.yml`.
  2. Read the new setup code from the log (`docker compose logs erelong`). It says it is a new setup code.
  3. Use the code to set a new password for an adult. A page for this arrives in a later stage, so for now open
     `http://<the server's address>:8000/docs`, find `POST /api/v1/setup/recover`, choose "Try it out", and send
     the code, the adult's name and the new password (at least 10 characters). A reply of 204 means it worked.
     If it says "That name is not an adult who has joined", the code is not used up: check the name and try
     again.
  4. Remove `ERELONG_NEW_SETUP_CODE` and restart erelong. Leaving it in prints a fresh code at every start.
  5. Sign in the usual way with the new password. All of that adult's other sign-ins have ended.
  The code works once, is kept only in memory, and exists only while the flag is set. Whoever can read the
  server's log can use it, which is the same trust as the first setup code.

## Backups

erelong keeps the family's lists in one database file, `erelong.db`, in the data volume. To copy it while erelong
is running (there is no need to stop it):

```
docker compose exec erelong erelong backup
```

It prints one line, `backup ok <path> <size> bytes`, and puts the copy in the `backups` folder of the data
volume (inside the container, `/data/backups/erelong-YYYYMMDD-HHMMSS.db`; the time is UTC). It checks the copy
before it says ok, and removes it if the check fails. The file and its folder can be read only by their owner,
because the copy holds the members' password hashes. To put the copy somewhere else, add `--to <folder>`.
Profile pictures are files in the `pictures` folder of the data volume, not rows in the database, so when there
are any the same command also copies them into a folder beside the database copy, with the same time in its
name (`erelong-YYYYMMDD-HHMMSS-pictures`); with no pictures there is no such folder. To restore them, put that
folder's files into `pictures` in the data volume, next to `erelong.db`. If you use PostgreSQL, the `pictures`
folder is still in the data volume: copy it yourself.

This works for the built-in SQLite database. If you use PostgreSQL (`DATABASE_URL`), the command says so and
stops; back that up with `pg_dump`.

To restore: stop erelong (`docker compose down`), copy the backup file over `erelong.db` in the data volume,
and start it again. Keep a copy somewhere other than the server too, for example another disk.

Backing up the family's data is the job of the family's own host (ADR-016), never an agent's: nothing here sends
a copy anywhere, and the copy stays on your machine until you move it.
