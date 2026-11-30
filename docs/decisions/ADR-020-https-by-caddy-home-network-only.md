---
status: proposed
status-note: drafted 2026-11-30 from the user's answers; awaiting ratification
owner: Chris Wells
kind: architecture
built: not started
proof: "queued for M1 stage 4, the Caddy guide in `docs/home-server.md` (`docs/arcs/m1/README.md`)"
supersedes: nothing
amends: nothing
revisit-when: the VPN is put in place
---
# ADR-020 — The family's erelong gets HTTPS from Caddy on Chris Wells's own domain, on the home network only

## Decision

The family's copy sits behind Caddy, with a real certificate for a name on Chris Wells's own domain. Caddy gets
the certificate by a DNS challenge, so nothing is opened to the internet: the name works on the home network only.
erelong's allowed host names default to that name (the Q19 debt fix). A VPN comes later and is not part of M1.

## Context

- Installing on a phone and working offline need HTTPS, since browsers allow service workers only on secure
  pages; v0.2 §9.4 required HTTPS and named Caddy, Tailscale and Cloudflare Tunnel (the napkins are out of git,
  ADR-003).
- The rebinding gap (STATUS, Known debt) closes once allowed host names are set.
- Chris Wells ruled it in the M1 bbq (`docs/bbq/2026-11-30-m1.md`, Q13 and Q16): "Home network only, but a vpn
  will be in place later."

Drivers:
- no app to install on every family phone
- nothing open to the internet

## Alternatives

### Caddy on your own domain, home only (chosen: no phone app, nothing exposed)
- Good: a real certificate every phone trusts; no open port.
- Bad: needs a domain and a DNS provider Caddy can drive; works only at home until the VPN.

### Tailscale (overruled)
- Good: HTTPS with no domain, and it works away from home.
- Bad: the Tailscale app on every family phone.

### Caddy open to the internet
- Good: live updates in the store.
- Bad: the sign-in page faces the whole internet.

## Consequences

- Away from home, the app works only from what the phone has kept (ADR-019) until the VPN exists.
- Chris Wells sets up Caddy on the home server himself (ADR-016).

## Asks left open

1. Which DNS provider runs the domain? Caddy needs that provider's module for the DNS challenge, and stage 4's
   guide names it.

## History

- 2026-11-30: drafted by makeadr (light route) from Chris Wells's answers to the M1 bbq Q13 and Q16.
