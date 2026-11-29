# Backlog: 2026-11-29-l-code-health-round-2

Record: `.sdlc/2026-11-29-l-code-health-round-2/change.md` · Branch: `2026-11-29-l-code-health-round-2` · Each part gets a short `plan-B<n>.md` when it starts and ends as one commit on the branch.

| ID | Slice | FRs | ACs | Deps | Size | Status |
|---|---|---|---|---|---|---|
| B1 | Guards: one active rule for guards and the review gate, web-fetch exempt (#157), CI growth check fails closed | CH-1, #157, todo | 1, 2, 3 | — | S | done |
| B2 | Baseline: one reader, no doctor crash, anchor and CI read the configured file at Base, strict waivers | CH-2, todo | 4, 5, 6 | B1 | M | done |
| B3 | Approval, guarded changes and security leftovers | todo | 7, 8, 9, 10 | B1 | M | done |
| B4 | Cleanups: dead code and imports, stepper reserved folders and status words, small copies once | CH-3 to CH-6, CH-9 to CH-11 | 11, 12, 13 | B2 | M | done |
| B5 | Speed: repeated per-call work once; code-health leftovers | CH-7, CH-12, todo | 14, 15 | B4 | M | done |
| B6 | Tests: CI hosts check once, overlap without a clock, shared fixtures, built once, pairs merged | CH-8, CH-13 to CH-15, todo | 16, 17, 18 | B5 | M | done |
| B7 | Docs and close-out: doc lines, spec 12 complete, todo file closed | CH-16, CH-17, todo | 19, 20 | B6 | M | todo |
