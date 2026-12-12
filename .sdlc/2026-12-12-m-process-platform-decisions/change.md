# Define settles platforms and child-process lifetimes before Build

## Why

In the 2026-12-11 BENCH-07 feature, the plan spawned processes and named platforms, but no decision said which platforms it supported or how a child process ends. Each review round then found one more platform or orphan case (Windows orphan reaping, a pipe left open), and Review closed only after the user cut scope twice. The advisor proposed: "Define should require a decision when a plan spawns processes or names platforms". The user: "làm luôn đi".

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| A change that starts processes or names platforms writes, in `## Decisions`, the platforms it supports (the rest in `## Out of scope`) and how each child process ends: its timeout, what kills it and its own children, and what a killed parent leaves behind | a checklist of process failure modes for every change | the decision bounds what Review asks for; a list for every change adds text to all of them |
| Review treats a finding on a platform `## Out of scope` leaves out as a ticket, never a bug, in the brief, the `code-reviewer` agent and its Cursor copy | leaving it to the reviewer | the reviewer reads the change file but had no rule saying a left-out platform isn't owed |
| Instructed, not checked by `state.py new` | matching "subprocess" or "Windows" in the change file | a text match on an open set of spellings is the recurring defect this repo avoids; the decision is a judgment |
| The process-text caps rise by what this rule adds (M flow 54,500, `s-track.md` 13,500) | trimming other text to fit | it is a new rule, which `.claude/rules/skills.md` says may raise a cap |

## Acceptance criteria

- **AC-001** Define (M and L, and S) says a change that starts processes or names platforms records the platforms it supports and how each child process ends.
- **AC-002** The review brief, the `code-reviewer` agent and its Cursor copy say a finding on a platform `## Out of scope` leaves out is a ticket.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_process_platform_decisions.py › test_define_records_platforms_and_how_each_child_process_ends | `python3 -m unittest discover -s tests -t tests -p test_process_platform_decisions.py -k test_define_records_platforms_and_how_each_child_process_ends` |
| AC-002 | tests/test_process_platform_decisions.py › test_review_tickets_a_finding_on_a_platform_left_out | `python3 -m unittest discover -s tests -t tests -p test_process_platform_decisions.py -k test_review_tickets_a_finding_on_a_platform_left_out` |

## Must never break

- A finding that is a wrong result, a crash or an unsafe accept on a platform the change supports stays a bug.
- The Cursor host copy matches `hosts.py build` (`hosts.py check` passes).

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py). Full suite on Python 3.10: 1190 tests OK (4 skipped); hosts.py check passes.
