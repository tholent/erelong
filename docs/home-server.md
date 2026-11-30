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
  `{"status":"ok","version":"0.1.0","commit":"…"}`. The commit should match the one you cloned
  (`git rev-parse HEAD`) when you built it with `GIT_COMMIT=$(git rev-parse HEAD) docker compose up --build`.

## Before the family really uses it

- **HTTPS.** Phones will not install erelong as an app, or run its notifications later, over plain `http`. Put it
  behind a reverse proxy (Caddy, for example) that serves HTTPS. Tell erelong about the proxy with
  `ERELONG_TRUSTED_PROXIES` in `docker-compose.yml` (the proxy's address, or its network such as
  `172.18.0.0/16`). Without it, erelong logs a warning, every visitor looks like the proxy, and a stranger's
  wrong guesses can lock the whole household out for a while.
- **Port.** Change `ERELONG_PORT` if 8000 is taken.
- **Only your own network.** Do not open the port to the internet without HTTPS in front of it. If the server can
  be reached from outside the home, also set `ERELONG_ALLOWED_HOSTS` to the name you use for it.
- **Backups.** Copy the `erelong-data` volume. A proper backup command comes in a later milestone.

## Settings

All are environment variables, set in `docker-compose.yml`.

| Setting | What it does | Default |
|---|---|---|
| `ERELONG_TRUSTED_PROXIES` | Addresses of reverse proxies whose forwarded headers are believed | `127.0.0.1` |
| `ERELONG_COOKIE_SECURE` | `auto` marks the sign-in cookie Secure when the visit is over HTTPS; `true` always; `false` never | `auto` |
| `ERELONG_ALLOWED_HOSTS` | Host names the server answers to, comma-separated; empty means any | empty |
| `ERELONG_TRUSTED_ORIGINS` | Extra origins allowed to make changes, for unusual proxy set-ups | empty |
| `ERELONG_FEATURES` | Feature switches that are on, comma-separated | none yet |
| `DATABASE_URL` | Use PostgreSQL instead of the built-in SQLite file, for example `postgresql://user:pass@host/erelong` | SQLite in `/data` |

## If something is wrong

- *The setup page says the code is not right.* Copy it again from the log; case and dashes do not matter. If you
  restarted the server before finishing setup, it printed a new code: use the latest.
- *"Too many tries".* Wait the number of minutes it says. Each name and each device has its own count.
- *You forgot the only adult's password.* There is no reset yet. Stop it and remove the volume
  (`docker compose down -v`) to start again, or ask Chris Wells.
