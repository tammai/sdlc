# Backlog: 2026-12-12-l-closed-loop

Record: `.sdlc/2026-12-12-l-closed-loop/change.md` · Branch: `tammai/spec-14-closed-loop` · Each part gets a short `plan-B<n>.md` when it starts and ends as one commit on the branch.

| ID | Slice | FRs | ACs | Deps | Size | Status |
|---|---|---|---|---|---|---|
| B1 | Intake queue: `queue.md` template, `intake.py add/set/collect`, `/sdlc:intake` | CLP-FR-001–004, 006 (set) | 1, 2, 3, 4 | — | M | done |
| B2 | Queue approvals: `Approve item` and `approve Q-<n>` in plan_approval's store; `intake.py next`, `set … approved` read it | CLP-FR-005, 006 (next) | 5, 6 | B1 | M | done |
| B3 | `/sdlc:start Q-<n>` and `--autopilot` for a fresh request; Ship marks the row done | CLP-FR-007, 008, 010 | 7, 8, 9 | B2 | M | done |
| B4 | `autopilot.py --queue` | CLP-FR-009 | 10 | B3 | M | done |
| B5 | `observe.py due/run`, `/sdlc:observe`, the `observed` event | CLP-FR-011–013 | 11, 12, 13 | B1 | M | todo |
| B6 | Close-out: spec status and tags, specs README, PRD non-goal, wiki, README, CHANGELOG; CLP-FR-014 as a todo | CLP-FR-014 | — | B4, B5 | S | todo |
