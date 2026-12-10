# ADR 0039: A design system measured from a live site seeds setup's design-system step

- **Status:** Accepted, 2026-12-10. Amends [ADR 0004](0004-ui-follows-the-design-system.md) and [ADR 0021](0021-impeccable-for-ui-design.md). Issue #192.
- **Deciders:** Tâm Mai.

## Context

Setup's `design-system` step knew two starting points: an app whose code already has a system, and a blank
greenfield repo, where builtin proposed a stock library with a minimal token set and impeccable ran its visual-world
interview. A team that starts from a live site measured by an extractor ([Refract](https://github.com/tammai/refract),
or another W3C DTCG / Stitch `DESIGN.md` one) already has its tokens, a `DESIGN.md` with `.impeccable/design.json`,
and a `ui-ontology.json` of measured contrast, touch targets and hover and focus states. Setup ignored them and
invented a system, or asked impeccable to.

## Decision

- `scaffold.py design` lists `referents`: folders within three levels of the root holding `ui-ontology.json` or
  `tokens.dtcg.json`, with the extractor files each has. The walk skips dot, dependency and build folders and links.
- A referent the user confirms is an established system in either mode (`design-mode.md` section 4): its token file
  is copied unchanged into the stack's tokens place and imported; builtin points `design-system.md` at it; impeccable
  takes the imported `DESIGN.md` and `.impeccable/design.json` without `/impeccable document` or the interview.
- sdlc may copy the team's imported `DESIGN.md` and `.impeccable/design.json` to the root, unchanged and with the
  user's yes. That places a file, it doesn't author one: ADR 0021's rule that sdlc never writes their content stands,
  and a different file already at the root is never overwritten.
- `design-system.md` gets an optional `Referent:` line. `sdlc:ui-reviewer` reads that folder's `ui-ontology.json`
  and cites its measured values as evidence; the system, the severity rules and the `VERDICT:` contract don't change.

## Consequences

- Seeded projects keep the measured look instead of a stock one, with no new config key: the referent is found from
  files each time and named in a project-owned doc.
- The referent describes someone else's site. Its numbers support a finding; they never make one High on their own.
- A referent kept somewhere deeper than three levels isn't listed; the user can still name it.
