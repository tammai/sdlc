# ADR 0023: Review aims for two rounds, one full review and one closing check

- **Status:** Accepted, 2026-11-08. Amends the review depths and the round rules in [ADR 0020](0020-sdlc-2-slim-process-core.md). Amended 2026-12-02 (decision 5, [#179](https://github.com/tammai/sdlc/issues/179)).
- **Deciders:** Tâm Mai, after features in cuti-os and bug-hunter took 3 to 9 review rounds.

## Context

Review had three code depths, a reviewer that reported only findings at confidence 80 or more in about 30 lines, and a round 2 that failed on any bug. The findings folders show where the extra rounds came from:

- **cuti-os** `claude-subscription` (5 rounds): every failing finding in rounds 2 to 4 says "added by the … fix" or "not fully gone". Each fix of a shared-state or identity bug broke the next thing. Rounds 3 and 4 were medium bugs only.
- **bug-hunter** `third-party-failures` (8 rounds, built-in review at `medium`): every high was the same class, a secret reaching the log in another encoding. It ended when one shared check covered every path. `security-pii-audit` and `more-stacks` show the same pattern: instance patches until a structural fix.
- Some rounds ran after a pass, by the user's choice.

Round 1 missed some findings, but most rounds were added by the fixes.

## Decision

1. **One code depth, the full one.** The built-in `code-review` runs as `high --max-findings all`; the plugin's reviewer runs the brief's one checklist.
2. **Round 1 reports everything:** no confidence-80 cut-off, no length limit, no limit to the diff's own files. A finding at 50–79 is `unconfirmed` and never fails the round. Each finding names its root cause, every instance, the structural fix when the class is open-ended, and what its fix must keep working.
3. **The fix pass fixes the class**, with a test that covers its variants, written first. An `unconfirmed` finding gets a test, and the test decides whether it's fixed or dropped. A finding whose fix is a design choice is decided once in `## Decisions`.
4. **Round 2 is the closing check:** full depth on the fixes and the code around them. It fails only on a high. Its medium and low bugs are fixed test first and closed by `verify.py`, with no round 3. `review_report.py` writes that verdict. The round-cap hook is unchanged: it stops for the user when round 2 fails, which now means a high. (A repo can allow up to 5 rounds since [0029](0029-configurable-review-round-cap.md), up to 9 from 2026-12-01, and up to 3 since 2026-12-02.)
5. **Round 2 and later run `sdlc:code-reviewer`, on every track** (2026-12-02). The built-in `code-review` runs round 1 only on S and M: it can't be told round 1's findings (text after its flags is the target), so each later round was a fresh full review. In the records, M and S features reviewed that way took 4 to 7 rounds and those reviewed by `sdlc:code-reviewer` mostly ended at round 2. The reviewer's prompt names round 1's report and the brief's Round 2 section; `review_report.py` refuses a second code review report. At the cap the user may also cut scope, recommended when the highs come from the last fixes.

6. **A fix stays inside the request** (2026-12-12). A finding whose fix would make the code reject, or return a different result for, an input the request's own words accept is a decision, not a bug: a ticket with the reviewer's case. It stays a bug when a caller following the request gets a wrong result, a crash, an unhandled error or an unsafe accept. A finding that reaches an AC only by reading it as "for all inputs" is a question for the spec, never a high. A fix that only adds or tightens a test is always made. The rule sits in each place a finding is rated: the brief's Severity, the reviewer agent, and the orchestrator's rating step on M, L and S, since the built-in `code-review` never reads the brief. Why: in the 2026-12-11 cost and quality audit, the worst HMAC attempts came from fixes that added rejections (one rejects a valid signature), the best from a finding that was a test gap, and the same finding was rated low, medium and high in different runs; those fixes also caused round 2, the largest cost on high-risk work.
7. **What is fixed after the last review stays small** (2026-12-12). From round 2 a medium or low bug is fixed without another round only when the fix adds or tightens a test or is a local correction inside the lines the change already touches; one that adds mechanism (a new function, module, code path, process, signal or platform handling) is a ticket, and an unconfirmed one is a ticket with its probe. A high whose fix adds mechanism goes to the user before it is built. In round 1, a structural fix larger than the change is recorded in `## Decisions` first. Why: in BENCH-07 (2026-12-11), a round-3 fix for an unconfirmed medium dropped stdin and was caught only because another high forced round 4, and three of the seven highs after round 1 came from earlier fixes; point 4's promise that a test and `verify.py` stand in for a reviewer holds only for small fixes.

## Consequences

- Round 1 costs more tokens and time. Fewer rounds should pay for it, but this is not yet measured against the M bar.
- A round-2 medium or low bug fix is checked by its test and `verify.py`, not by a reviewer.
- The built-in review's `--max-findings all` stays for the user's own later `/code-review` calls until they pass `--max-findings default`.
