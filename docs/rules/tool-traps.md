# Tool traps — erelong

Each trap a tool has set and what to do instead, so it is learned once, kept by the `records` rule "When a tool sets a trap".

| tool | the trap | do this instead | found |
|---|---|---|---|
| git | `git rev-parse --short HEAD origin/main` fails with "fatal: Needed a single revision": `--short` takes one revision only. Hit twice (2026-11-27, 2026-11-30); the push itself had worked both times. | compare with `git rev-parse HEAD` and `git ls-remote origin refs/heads/main`, or run `git rev-parse --short` once per revision | 2026-11-30 |
| docker | In a session started before the user was added to the `docker` group, `docker` fails with "permission denied while trying to connect to the docker API at unix:///var/run/docker.sock" (`id` shows no `docker`, though `getent group docker` lists the user). Hit 2026-11-30. | run it as `sg docker -c "docker ..."`; a fresh login makes plain `docker` work | 2026-11-30 |
| git | The root `.gitignore` (Python template) has `lib/`, which silently hid `web/src/lib/`. Everything built and tested on disk, and CI failed only on a fresh clone. Hit 2026-11-30. | after adding source folders run `git status --ignored` and `git check-ignore -v <path>`; prove a push with a fresh `git clone` of the remote and the checks run there | 2026-11-30 |
