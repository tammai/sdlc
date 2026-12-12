# Review's command budget stops costing a retry on every call

## Why

In Review, `hooks/prove_budget.py` bounds every command that isn't the project's own. It returns `updatedInput` for every such call, even when it changed nothing. Auto mode treats that as a new command it hasn't reviewed and makes the agent send it again, so every quick read (`head`, `wc -l`) and every bookkeeping call costs a retry. It also refuses a chain of the plugin's own `state.py`, `diff_stats.py` and `review_report.py` calls and of `grep`/`sed -n` reads, and it wraps a command that already carries a `timeout` a second time. All of this showed in the 2026-12-12 session that ran BENCH-07's Review (dozens of retries). The 2026-12-11 audit found the same: six of ten runs had Bash calls denied under bypass mode (BENCH-03). The user's request: "dùng advisor rồi quyết định, bỏ qua bước benchmark vì nó tốn kém, chỉ cần thực hiện các bước để tối ưu, ưu tiên hàng đầu vẫn là code quality". The advisor ranked this fourth; an investigation (`hooks/prove_budget.py:232`, `is_quick`, `wrap_step`) found the causes.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| A command the hook leaves as it is gets no output at all | always rewriting the tool's `timeout` field | an unchanged command needs no bound: every step ends on its own or carries one |
| The plugin's `state.py`, `review_report.py` and `diff_stats.py`, at the plugin's own path (checked like `verify.py`), are quick steps | allowing any script with those names | they run no project code; a lookalike in the project stays a slow step |
| `grep` and `sed -n` with a line-range script (`10,20p`, `5p`, `$p`) are quick reads; any other `sed` is not | adding `find`, `jq` or any `sed` | `sed` can write (`-i`, `w`) or run commands (`e`); `find -exec` likewise |
| A step that starts with `timeout -k 5 <n>` (or `gtimeout`) with n at most the budget is already bounded: left as it is, but still counted as the chain's one slow step | wrapping it again | two bounded steps chained could still run past the budget |

## Acceptance criteria

- **AC-001** In Review, a command the hook doesn't change produces no hook output.
- **AC-002** The plugin's own `state.py`, `review_report.py` and `diff_stats.py` chain without a timeout; the same names outside the plugin are still bounded.
- **AC-003** `grep` and `sed -n` line-range reads chain as quick reads; `sed -i`, a `w` or `e` script is still bounded.
- **AC-004** A step already bounded at or under the budget isn't wrapped again; one over the budget is; two bounded steps chained are refused.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_prove_budget_quiet.py › test_a_command_left_as_it_is_gets_no_output | `python3 -m unittest discover -s tests -t tests -p test_prove_budget_quiet.py -k test_a_command_left_as_it_is_gets_no_output` |
| AC-002 | tests/test_prove_budget_quiet.py › test_the_plugins_bookkeeping_scripts_chain_untimed | `python3 -m unittest discover -s tests -t tests -p test_prove_budget_quiet.py -k test_the_plugins_bookkeeping_scripts_chain_untimed` |
| AC-003 | tests/test_prove_budget_quiet.py › test_grep_and_sed_line_ranges_are_quick_reads | `python3 -m unittest discover -s tests -t tests -p test_prove_budget_quiet.py -k test_grep_and_sed_line_ranges_are_quick_reads` |
| AC-004 | tests/test_prove_budget_quiet.py › test_a_step_already_bounded_is_not_wrapped_again | `python3 -m unittest discover -s tests -t tests -p test_prove_budget_quiet.py -k test_a_step_already_bounded_is_not_wrapped_again` |

## Must never break

- A slow command in Review (the suite run by hand, an ad-hoc script) is killed at the budget; background runs and Monitor stay refused; the project's own commands, `verify.py` alone and Ship's one call stay untouched.
- The hook is best effort against the agent (it reads command text); it stays silent outside Review and never blocks on its own error.

## Out of scope

- Folding `advance 4` into `ship.py` (a flow change, not this hook).
- `find` and `jq` as quick reads.

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py). Full suite on Python 3.10: 1150 tests OK (4 skipped).
