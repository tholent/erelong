---
status: accepted
status-note: ratified by Chris Wells on 2026-11-30
ratified-by: Chris Wells
ratified-on: "2026-11-30"
owner: Chris Wells
kind: process
built: not started
proof: queued for the M0 session's CI (`docs/bbq/2026-11-30-napkin-v0.3-m0.md`, Kickoff)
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
