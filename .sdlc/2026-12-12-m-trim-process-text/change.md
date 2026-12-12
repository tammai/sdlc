# Trim the repeated process text an M or S feature reads

## Why

Every API call re-reads the process text in context: in the 2026-12-11 audit it was 85k of a session's 101k tool-result characters, and main-session context per call was about twice vanilla's (BENCH-03). The orchestrator's phase files restate the same rules in several places (the round-cap procedure, the asking rules, the review choice, paths), so cutting the repeats saves tokens on every call without dropping a rule. The user's request: "dùng advisor rồi quyết định, bỏ qua bước benchmark vì nó tốn kém, chỉ cần thực hiện các bước để tối ưu, ưu tiên hàng đầu vẫn là code quality", then "làm tiếp thay đổi 6 đi". The advisor's condition: remove only duplication, last, with the text-pinning tests green unchanged.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| Remove only repeated text: a rule stated twice keeps its fullest statement in the file the step runs from, and the other place points to it by step name (the gate mechanics and the skips are the orchestrator's **Asking** and **Configured skips**, loaded with every flow) | rewording or dropping rules to hit a number | code quality first: no rule may go |
| The M flow files (`flow.md`, `flow-define.md`, `flow-build.md`, `flow-review.md`, `flow-ship.md`) at most 54,000 characters together (from 56,375; 53,649 after the trim) and `s-track.md` at most 13,300 (from 13,573; 13,293 after), held by a test that fails when the text grows back | halving them (the audit's target); the 50,000 and 12,300 first planned | only about 5% turned out to repeat: the first caps could be met only by cutting rules |
| `s-track.md` stays self-contained (an S change reads it alone) | pointing it at the M files | the S track must not load the M files |
| Every existing test that pins process text passes unchanged | editing pinned phrases | the pinned phrases are the rules other tests rely on |

## Acceptance criteria

- **AC-001** The five M flow files together are at most 54,000 characters.
- **AC-002** `s-track.md` is at most 13,300 characters.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_process_text_size.py › test_the_m_flow_files_stay_under_their_cap | `python3 -m unittest discover -s tests -t tests -p test_process_text_size.py -k test_the_m_flow_files_stay_under_their_cap` |
| AC-002 | tests/test_process_text_size.py › test_the_s_track_stays_under_its_cap | `python3 -m unittest discover -s tests -t tests -p test_process_text_size.py -k test_the_s_track_stays_under_its_cap` |

## Must never break

- No rule, gate, stop, command or path goes: each removed sentence is restated elsewhere in the file the step reads, or in a file that step already prints (`state.py advance` prints the phase files).
- Every test in the suite passes with no test file edited but the new one.
- `s-track.md` is still read alone for an S change.

## Out of scope

- `SKILL.md`, `commands/start.md` and `brief.py`'s output.
- Folding `advance 4` into `ship.py`.

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py), the caps' test change re-run red at Base. Full suite on Python 3.10: 1160 tests OK (4 skipped), with no existing test edited.
