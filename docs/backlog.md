# Backlog

Open work from the [2026-12-11 cost and quality benchmark](audits/2026-12-11-cost-quality-benchmark.md). In this order; measure each with item 1 before starting the next.

1. **BENCH-07: a decision-grade benchmark, in Python.** Four features sized by the plugin; previous release, candidate and vanilla; mutation score of each run's own tests as the primary quality metric; cost summed over transcript segments; stops at gates classified apart from failures; normalised, pairwise judging by two models. A cheap tier per release (3 runs, objective metrics, about $15) and a full tier for cost or quality work (5 runs per cell, about $60).
2. **Measure unforced sizing (track S)** and a control arm of vanilla with the item 4 rules plus one fresh `/code-review`.
3. **BENCH-01: scope rule for fixes that change behaviour.** At the orchestrator's rating step (`flow-review.md` § 3, `s-track.md` step 5) and in `review-brief.md`, `flow-build.md`, `agents/code-reviewer.md`, spec 03 (SCO-FR-023, SCO-FR-030), ADR 0023. Behaviour-changing fixes for input the request accepts become tickets; test-only fixes stay automatic; an AC read as "for all inputs" is never a high.
4. **BENCH-02: test rules** in `templates/project/rules/tests.md`: a known-answer value per behaviour; each input class first and last, in one table; name the wrong implementation each test kills; a new rejection also tests the nearest valid input; the constant-time exception to "mock only at boundaries"; no round or finding ids. In the code-style rule: no defensive code that can't run.
5. **BENCH-03 and BENCH-04: cost cuts, each measured.** Cap reviewer output; a short, verify-only round 2; fold bookkeeping calls; halve the process text; find the Bash denials under bypass mode; check the main session's cache TTL.
6. **BENCH-06: document team mode's cost** in setup and the docs.
7. **BENCH-05: let the benchmark answer or classify gate stops** (trust anchor, review round cap) in unattended runs.
