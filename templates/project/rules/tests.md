---
paths:
{{config.areas.tests|yaml_list}}
---
<!-- Managed by the sdlc plugin v{{plugin_version}}; regenerated on upgrade. Change paths via "areas.tests" in .sdlc/config.json. -->
# Tests (sdlc policy)

- Write the failing test first and watch it fail for the right reason (`sdlc:test-driven-development`).
- Assert observable behavior, not implementation details; one behavior per test, named after it.
- Never commit `.only`, `.skip`, `xit`, `@pytest.mark.skip` or a retried/flaky test to get green. Fix it or report it.
- Never weaken an assertion or delete a test to make it pass; that needs the user's explicit OK.
- At least one known-answer value per behaviour: an expected value from the spec, a standard's test vector or a hand calculation, never one the code under test computes. The others may be derived.
- Test each input class the request names at its first and last value (empty and one, the smallest and largest allowed), not only a typical one.
- For each requirement, know the plausible wrong implementation its test kills (off by one, the wrong encoding, a check skipped); a test no such mistake would fail tests nothing.
- A change that makes the code reject an input also tests that the nearest valid input is still accepted.
- Use real code over mocks where it's cheap; mock only at system boundaries (network, clock, randomness). The exception: a spy, for a property the request demands that no output shows (a constant-time compare, a cache hit).
- Name tests after the behaviour, never a review round or finding: no round or finding ids in test names or comments.
- Run the full suite with the `test` command from `.sdlc/config.json` before claiming anything passes; filtered runs don't count.
