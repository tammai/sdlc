# Backlog

Open work from the [2026-12-11 cost and quality benchmark](audits/2026-12-11-cost-quality-benchmark.md). In this order; measure each with item 1 before starting the next.

1. **BENCH-07: a decision-grade benchmark, in Python.** Done: `bench/` ([README](../bench/README.md); procedure: [Benchmark a release](runbook.md#benchmark-a-release)). The first release-tier run is the maintainer's call. Follow-ups:
   - Probe that `claude -p "/sdlc:start …"` expands the slash command (a run's transcript names the skill); nothing yet notices a run where it didn't.
   - Windows: kill an orphaned `claude` on resume only after checking its creation time (`GetProcessTimes` through `ctypes`); today it is left to finish.
   - Feed `procs.run` input from a temporary file so its wait can be sliced again (Ctrl-C during the install on Windows), and give the install a timeout.
   - A run folder held by an orphan skips that cell and names it, instead of stopping the batch.
   - A pid file for judge calls; on POSIX, check a leaderless group's command before killing it.
   - Decide per mutant, in its WHY.md, the ones a request arguably allows (shop-rounding `06`, `07`, `10`; sum `10-sorts-input`).
   - Score and judge scratch under the run area; a lock against two `run`s on one `--out`; check that `pnpm install` leaves the base clean; a shorter offline probe in the shipped-features test.
2. **Measure unforced sizing (track S)** and a control arm of vanilla with the item 4 rules plus one fresh `/code-review`.
3. **BENCH-01: scope rule for fixes that change behaviour.** At the orchestrator's rating step (`flow-review.md` § 3, `s-track.md` step 5) and in `review-brief.md`, `flow-build.md`, `agents/code-reviewer.md`, spec 03 (SCO-FR-023, SCO-FR-030), ADR 0023. Behaviour-changing fixes for input the request accepts become tickets; test-only fixes stay automatic; an AC read as "for all inputs" is never a high.
4. **BENCH-02: test rules** in `templates/project/rules/tests.md`: a known-answer value per behaviour; each input class first and last, in one table; name the wrong implementation each test kills; a new rejection also tests the nearest valid input; the constant-time exception to "mock only at boundaries"; no round or finding ids. In the code-style rule: no defensive code that can't run.
5. **BENCH-03 and BENCH-04: cost cuts, each measured.** Cap reviewer output; a short, verify-only round 2; fold bookkeeping calls; halve the process text; find the Bash denials under bypass mode; check the main session's cache TTL.
6. **BENCH-06: document team mode's cost** in setup and the docs.
7. **BENCH-05: let the benchmark answer or classify gate stops** (trust anchor, review round cap) in unattended runs.
