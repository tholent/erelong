---
status: accepted
status-note: ratified by Chris Wells on 2026-12-01
ratified-by: Chris Wells
ratified-on: "2026-12-01"
owner: Chris Wells
kind: design
built: partial
proof: web/src/lib/look.test.ts
owed: "a look at the stage 4 screens and at profile pictures by Chris Wells (switches `today`, `views`, `sharing`, `pictures`)"
supersedes: nothing
amends: nothing
revisit-when: the family's M1 walkthrough asks for a different look
---
# ADR-024 — erelong's look: warm paper and one accent, each person's own look, light or dark, and a swipe menu to move a card on a phone

## Decision

Every screen is built to the look sheet `docs/arcs/m1/look-sheet.html` as it stood when Chris Wells wrote "look
approved" on 2026-12-01 (commit `f327baa`). Its generated colour block is the set of tokens, and
`web/src/app.css` takes them. In short:

- **Colour.** Warm paper, dark ink and one accent, as the app already has, plus `well` (a column's surface), `edge`
  (the border of anything pressed or typed in), `done` (always a tint of the chosen accent), amber for "soon" and
  brick red for "late" or "danger" (each also said in words), and a focus ring. Type is the serif for headings and
  the system sans-serif for everything else; spacing is one scale of seven steps; anything pressed is at least 44px.
- **Each person's own look.** A person chooses a *look* (Paper, Stone or Plain), an *accent* (Green, Blue, Plum or
  Graphite) and *light, dark or auto* (auto follows the device). The choice is stored per member on the server, and
  the light-or-dark choice is also kept on the device so the sign-in page honours it. There is no free colour
  picker.
- **A card.** A circle on the left finishes it (finishing settles it into the done tint with one plain line, "Done.
  3 of 6 finished on this board."; no confetti, sound or points; reduced motion switches the movement off). It shows
  its title, then only what it has: a due date, a checklist count, and who it is for.
- **Who it is for.** A round picture, or with none the person's initial on a colour. A person is given one of
  eight colours when they join (no two alike in a household while there are fewer than nine), and can change it.
  The initial is always readable, so colour is never the only signal. Pictures themselves come in M1 stage 4.
- **Moving a card.** On a phone, one column shows at a time with tabs that hold the counts, and a card moves by its
  swipe menu (swipe left: "Move to <column>" buttons), with a three-dots button for anyone who cannot swipe. On a wide
  screen a card can also be dragged. Every board says who can see it, in words, under its name.
- **Readable by test.** Every text pair, in every look, accent and mode, keeps 4.5 to 1 against what it sits on, and
  every pressable edge 3 to 1; a test fails the build otherwise.

## Context

- Q18 of the M1 bbq (`docs/bbq/2026-11-30-m1.md`) asked for a look sheet, ruled before any screen, holding for
  every screen; P10 (`AGENTS.md`) asks for plain, calm wording and a look of its own.
- Chris Wells ruled it on 2026-12-01 in two rounds, recorded word for word in `docs/arcs/m1/README.md` (Stage 2
  notes): the palette "looks great" and should be customizable; the circle stays; initials become a picture, or
  initial and colour; a swipe menu moves a card between columns; the label under a board's name; "let's include an
  override (dark/light/auto)"; then "look approved". Asked how far to customize, he took the recommendation: per
  person, presets and an accent; pictures drawn now and built later; person colours given automatically and
  changeable.
- He did not answer the sheet's last question, whether the swipe menu replaces dragging everywhere. This ADR takes the
  lead's reading (phone only; dragging stays on a wide screen). If he meant otherwise, that is an amendment.
- Profile pictures are not in M1's plan (`docs/bbq/2026-11-30-m1.md`, Defaulted); they come in stage 4 with an
  upload, storage that `erelong backup` covers, and a security look.

Drivers:
- Plain and calm, with a look of its own (P10)
- Visible and easy on an ADHD brain: few colours, each with one job (P1)
- Readable by everyone in a family, in light and in dark
- A finished card pays off at once, quietly (P5)

## Alternatives

### Presets and a fixed set of accents, per person (chosen: readable by construction)
- Good: every combination can be tested for contrast; each person still has a look that is theirs.
- Bad: no exact colour; a family wanting one must ask for a new preset.

### Any colour, with the app correcting what is unreadable
- Good: total freedom.
- Bad: more code, and screens that look unlike the rest of the family's. Not chosen.

### One household look, set by an adult
- Good: simplest.
- Bad: no one has a look of their own. Not chosen.

### A household default with a per-person override
- Good: both.
- Bad: biggest; two screens and two rules. Not chosen for M1.

## Consequences

- Stage 2 gains a small API addition: a member's `appearance` (look, accent, mode) and person colour, a migration
  (0003) with an upgrade test, tests, and a switch (ADR-014), plus an account-page section "How erelong looks". This
  was beyond the stage 2 prompt and is recorded in `docs/arcs/m1/README.md`.
- A future look, accent or colour is added to one table and the contrast test; no screen changes.
- Adding a pressable thing means giving it `edge`, a 44px target and a focus ring.

Confirmed by: the contrast test above, for what a test can show; and Chris Wells's look at the end of stages 2, 3 and
4 for the rest (Q7).

## History

- 2026-12-01: drafted by makeadr (light route) from Chris Wells's rulings on the look sheet. Status is proposed: "look approved" ruled the sheet; the ADR waits for his ratification.
- 2026-12-01: built is now partial: tokens, contrast test, avatar, account section, board list, board and card page landed switched off (`0242dbc`). Earlier values: `built: not started`; `proof: "queued for M1 stage 2 (`docs/arcs/m1/README.md`)"`.
- 2026-12-01: ratified by Chris Wells ("ratified", after looking at the stage 2 screens, who also wrote "look approved"). Earlier values: `status: proposed`; `status-note: drafted 2026-12-01 from Chris Wells's look-sheet rulings; awaiting ratification`.
- 2026-12-01: stage 4 built profile pictures (`pictures` switch; `backend/src/erelong/pictures.py`, `web/src/lib/Avatar.svelte`) and the Today screen in the same look. Header owed text changed. Earlier value of `owed`: "profile pictures (stage 4); a look at the screens by Chris Wells; the Today screen and trip view use the same look in stages 3 and 4".
