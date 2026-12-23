---
name: verification-before-completion
description: Runs the verification commands and reads their output before any claim that work is complete, fixed or passing. Use before saying done, committing or opening a PR.
---

# Verification Before Completion

A claim that work is complete, fixed or passing rests on a command's output from this session, run after the last change it covers. The user acts on the claim, so a guess costs them more than the check does.

1. Name the command that would prove the claim, and run it whole.
2. Read its exit code and failures.
3. State the result with that evidence. If it failed or you couldn't run it, say that instead.

One passing run is enough: don't repeat it unless something it covers changed since.

| Claim | Needs | Not enough |
|---|---|---|
| Tests pass | the test command's output, 0 failures | an earlier run from before the last change |
| Linter clean | the linter's output, 0 errors | a partial check |
| Build succeeds | the build command, exit 0 | the linter passing |
| Bug fixed | the original symptom's test, passing | the code changed |
| Regression test works | seen failing without the fix, passing with it | passing once |
| An agent finished | its diff | its own report |
| Requirements met | each requirement checked | the tests passing |
