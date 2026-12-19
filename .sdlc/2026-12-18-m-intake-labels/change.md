# Intake reads priority, size and type from an issue's labels

## Why

The request (from the Orca coordinator, for anh Tâm): "intake: đọc label theo quy ước trên GitHub issue để điền sẵn priority, size, type cho ứng viên." `intake.py collect` already reads each issue's `labels`, but `/sdlc:intake` still guesses every row's size and priority. A team that labels its issues `priority:high`, `size:M`, `type:bug` should get those values as given. The SDLC Loop app (another repo) reads `collect`'s JSON, so the three keys are a contract: each `issue` candidate may carry `priority` (`"high"`, `"normal"`, `"low"`), `size` (`"S"`, `"M"`, `"L"`) and `type` (a lowercase name), each absent when no label sets it.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| A label is `<prefix>:<value>` with the prefix and value read case-insensitively and spaces around the colon ignored (`Priority: High` counts); the value comes out as `high`/`normal`/`low`, `S`/`M`/`L`, or the lowercased type name | an exact-case match only | the request says "không phân biệt hoa thường"; GitHub label names are typed by hand |
| `type` comes from the `type:<name>` label | GitHub's native issue type (`issueType`) | during Build the coordinator relayed a switch to the native issue type, then anh Tâm's reversal back to the label, as first contracted; the build follows the reversal and nothing of the detour is left |
| A `type:` value is valid when it is 1 to 40 characters of `a-z`, `0-9`, `.`, `_`, `-` after lowercasing; anything else (empty, spaces, other characters) is a strange value | any text after `type:` | the value goes into the queue's reason cell and the app's UI; a closed shape keeps label text from carrying table or shell characters |
| The same value twice (`size:M` and `size:m`) is not a conflict | an error for any repeat | the values agree, so nothing is lost |
| A strange value or a conflict drops only that key and adds one line to `errors`, `issue #<n>: label size:XL isn't size:S, M or L: size left out` or `issue #<n>: labels size:S and size:L disagree: size left out`, each label cut to 60 characters; a strange value is named first when a prefix has both | dropping the candidate; failing `collect` | the request: "bỏ khoá đó và thêm một dòng vào `errors`"; the other keys and the candidate stay |
| `/sdlc:intake` takes a row's size and priority from the candidate when it has them, and its reason names the label (`priority from label`); `type` is shown and written into the reason (`type: bug`), never a column | a `type` column in queue.md | the request: "type chỉ để hiển thị và ghi vào lý do"; the queue's table shape is read by `intake.py`, autopilot and the app |
| Names kept as the request gives them: `priority`, `size`, `type` | other names | they match the queue's own columns; nothing in sdlc needs another name, so no ask to the coordinator |

## Acceptance criteria

- **AC-001** An issue labelled `priority:high`, `size:M` and `type:bug`, in any letter case and with spaces around the colon, comes out of `collect` with `"priority": "high"`, `"size": "M"`, `"type": "bug"`; each of `priority:normal|low` and `size:S|L` maps the same way.
- **AC-002** An issue with none of these labels has no `priority`, `size` or `type` key, and no todo, code-health or observe candidate ever has one.
- **AC-003** Two labels of one prefix with different values (`size:S` and `size:L`) leave that key out and add one line to `errors` naming the issue number and both labels; the issue's other keys stay, and the same value twice (`size:M`, `Size:m`) gives `"size": "M"` with no error.
- **AC-004** A strange value (`size:XL`, `priority:urgent`, `type:` with nothing or with a space after it) leaves that key out and adds one line to `errors` naming the issue number and the label; the issue's other keys stay.
- **AC-005** With config `intake.labels` set, `collect` keeps exactly the issues it kept before, and each kept issue carries its label keys.
- **AC-006** `commands/intake.md` tells the agent to take a row's size and priority from the candidate's `size` and `priority` when present instead of judging them, and to show `type` and write it into the reason.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_intake_labels.py › test_labels_fill_priority_size_and_type | `python3 -m unittest discover -s tests -t tests -p test_intake_labels.py -k test_labels_fill_priority_size_and_type` |
| AC-002 | tests/test_intake_labels.py › test_no_label_no_key | `python3 -m unittest discover -s tests -t tests -p test_intake_labels.py -k test_no_label_no_key` |
| AC-003 | tests/test_intake_labels.py › test_disagreeing_labels_drop_the_key_with_an_error | `python3 -m unittest discover -s tests -t tests -p test_intake_labels.py -k test_disagreeing_labels_drop_the_key_with_an_error` |
| AC-004 | tests/test_intake_labels.py › test_a_strange_value_drops_the_key_with_an_error | `python3 -m unittest discover -s tests -t tests -p test_intake_labels.py -k test_a_strange_value_drops_the_key_with_an_error` |
| AC-005 | tests/test_intake_labels.py › test_the_label_filter_is_unchanged | `python3 -m unittest discover -s tests -t tests -p test_intake_labels.py -k test_the_label_filter_is_unchanged` |
| AC-006 | tests/test_intake_labels.py › test_the_intake_command_uses_the_candidates_values | `python3 -m unittest discover -s tests -t tests -p test_intake_labels.py -k test_the_intake_command_uses_the_candidates_values` |

## Must never break

- `collect`'s existing keys (`key`, `kind`, `title`, `text`, `url`, `skipped`, `errors`, `note`) and the `intake.labels` filter behave as before.
- A label, however malformed (not a dict, no name, a non-string name), never crashes `collect`.
- Label text stays content: it reaches `errors` and the candidate only as JSON values, never a command line.

## Out of scope

- Writing labels back to GitHub, or reading other trackers' labels.
- GitHub's native issue type (`issueType`): dropped by anh Tâm's decision during Build.
- Labels approving a row (spec 14 D2 stays: only the owner approves).
- A `type` column in `queue.md` or in `intake.py add`.

## Review

No review ran: low risk, no trigger fired; every AC red then green (verify.py). Full suite on Python 3.10: 1348 tests OK (4 skipped). The type source went to the native issue type and back to the label during Build (anh Tâm's decisions via the coordinator); the tests were re-run red at Base each time.
