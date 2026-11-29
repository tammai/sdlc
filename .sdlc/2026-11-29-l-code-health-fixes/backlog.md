# Backlog: 2026-11-29-l-code-health-fixes

Record: `.sdlc/2026-11-29-l-code-health-fixes/change.md` · Branch: `2026-11-29-l-code-health-fixes` · Each part gets a short `plan-B<n>.md` when it starts and ends as one commit on the branch.

| ID | Slice | FRs | ACs | Deps | Size | Status |
|---|---|---|---|---|---|---|
| B1 | Security guidance reaches the reviewer: llm.py builds its prompts through review_api (CH-1) | CH-1 | 1, 2 | — | M | done |
| B2 | State and stage helpers: bolded backlog IDs, one stage pattern, stages numbered 1-4 in flow.md and specs (CH-4, CH-18, CH-5) | CH-4, CH-5, CH-18 | 3, 4, 5 | — | S | done |
| B3 | Hot paths: commit-review git storm, header-only state scans, one rev-parse, one transcript read, stepper reads (CH-2, CH-3, CH-21 part, CH-9, CH-8) | CH-2, CH-3, CH-8, CH-9, CH-21 | 6, 7, 8, 9, 10 | B2 | M | done |
| B4 | CI: concurrency, vendored contract tests in the suite, parser parity test (CH-7, CH-11, CH-10) | CH-7, CH-10, CH-11 | 11, 12, 13 | — | S | done |
| B5 | Dead code (CH-12) | CH-12 | 14 | B1 | S | todo |
| B6 | One git runner, one config reader, shared review-record helpers, small copies once (CH-13, CH-14, CH-15, CH-19, CH-20, CH-21 rest) | CH-13, CH-14, CH-15, CH-19, CH-20, CH-21 | 15, 16, 17, 18, 21 | B3, B5 | M | todo |
| B7 | Host hook in parallel, workbench command lexed once (CH-16, CH-17) | CH-16, CH-17 | 19, 20 | B6 | S | todo |
| B8 | Test suite: shared fixtures, repeated tests merged, setup built once per class (CH-22 to CH-26) | CH-22, CH-23, CH-24, CH-25, CH-26 | 22, 23 | B4 | M | todo |
| B9 | Docs: spec IDs unique, stale spec and docs lines, track matrix totals, Model selection pointer (CH-6, CH-27, CH-28) | CH-6, CH-27, CH-28 | 24, 25, 26 | B2 | M | todo |
