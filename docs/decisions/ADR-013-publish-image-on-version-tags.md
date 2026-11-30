---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: partial
proof: "`.github/workflows/ci.yml`"
owed: "the first publish to ghcr.io, which happens when v0.1.0 is tagged at the end of M1"
supersedes: nothing
amends: nothing
---
# ADR-013 — CI builds the image on every push, and publishes it only when a version is tagged

## Decision

CI builds and tests the Docker image on every push. The image is published to `ghcr.io/tholent/erelong` only
when a version tag is pushed. Each milestone is a version: M0 is v0.1.0, each later milestone the next minor
version, and v1.0.0 is the M5 public release.

## Context

- Chris Wells ruled it in the napkin bbq (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Q13). The version numbers were
  defaulted there with a veto line; v1.0.0 as the M5 release is the earlier bbq's Q12
  (`docs/bbq/2026-11-27-napkin-design-spec.md`).
- The repository is public, so a published image is public too. The home server pulls from ghcr.io.

Drivers:
- the home server should run known versions
- half-finished work should not go out as an image

## Alternatives

### Build always, publish on tags (chosen: every change tested, only known versions published)
- Good: the home server runs a named version, and every push is still built.
- Bad: a fix reaches the home server only when a version is tagged.

### Publish on every push to main
- Good: the newest image is always there.
- Bad: half-finished work goes out.

### Publish nothing until M5
- Good: nothing public before the release.
- Bad: the home server has to build the image itself.

## Consequences

- Tagging a version is a public act, done on Chris Wells's word.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answer to the napkin bbq Q13.
- 2026-11-30: ratified by Chris Wells. Earlier values: `status: proposed`; `status-note: drafted 2026-11-30 from the user's answers; awaiting ratification`.
- 2026-11-30: amended by Chris Wells; see the Amendment below. Header changed by the M0 close-out: earlier values `built: not started` and `proof: queued for the M0 session's CI (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)`.

## Amendment — 2026-11-30, Chris Wells

Touches: Decision, the sentence "Each milestone is a version: M0 is v0.1.0, each later milestone the next minor
version". Ruled by Chris Wells when M0 was marked complete.

Chris Wells, word for word: "we will tag v0.1.0 on completion of m1, v0.2.0 on m2, etc..."

1. **M0 is not tagged.** The tag for a version is made when its milestone is complete: v0.1.0 at the end of M1,
   v0.2.0 at the end of M2, and so on in step through M4. Until then CI builds and tests every push and publishes
   nothing.
2. **Unchanged.** v1.0.0 is still the M5 public release (ADR-005). Tagging is still a public act, done on Chris
   Wells's word. CI still publishes only on a version tag.
3. **Pre-release version: ruled.** Chris Wells, word for word: "yes, 0.0.0 until m1 is finished". The package
   version (`backend/pyproject.toml`, reported by `/healthz`) reads `0.0.0` until v0.1.0 is tagged at the end of M1.
   `docker-compose.yml` still names the image `ghcr.io/tholent/erelong:v0.1.0`, which does not exist yet, so
   Compose builds it on the server.
4. **Header.** `built` is `partial`: CI builds and tests the multi-arch image on every push; the publish step has
   not run, because no tag has been made.
- 2026-11-30: Chris Wells ruled the pre-release version: `0.0.0` until M1 is finished (amendment point 3).
