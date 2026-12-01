# A settings menu for /sdlc:setup

## Why

**Request (verbatim):** "should we add a ui for user change settings?" (then "yes" to: an interactive `/sdlc:setup settings` in the terminal, not a web GUI).

A downstream repo's settings live in `.sdlc/config.json`, and ten `/sdlc:setup <name>` subcommands change them, listed in one crowded row of the Commands table. Nothing shows a user what their repo is set to now next to what they could change. `/sdlc:setup settings` shows every setting with its current value, whether it's the default, and whether a relaxation is still waiting for the user's acceptance; then it asks which to change and changes it through the existing subcommand, so validation and the trust anchor stay as they are.

**The user's words:** chose the terminal menu over a web or GUI editor (recommended because a second writer would have to repeat every setter's checks and trust-anchor notice).

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| A read-only `scaffold.py settings` that reports, and the command text runs the menu | The menu writing `.sdlc/config.json` itself | Each setter already validates and the trust anchor watches its writes; one writer per key |
| Each row: setting, the value the hooks honour, the value config asks when it differs (`pending`), default or not, the `/sdlc:setup` command that changes it | Printing the raw merged config (`scaffold.py config` already does) | The user needs what counts now and how to change it, not every key |
| `commands`, `packages`, `areas`, `ci`, `rules` listed as edited by hand (then `/sdlc:upgrade` after `commands` or `ci`) | Menu entries for them | They are free-form lists; a form for them is the GUI that was ruled out |
| The menu asks in three steps with the question tool: group, setting, value | One question with every setting | The question tool takes 2–4 options per question |
| A review-rounds raise picked in the menu is said to apply to features started after it is committed | Treating the menu answer as the typed `/sdlc:setup review-rounds <n>` | Only the typed prompt raises an active feature's ceiling (ADR 0029) |

## Acceptance criteria

- **AC-001** Given a repo set up with no overrides, when `scaffold.py settings` runs, then it lists mode, skip, approval, guards, review_rounds, team, done, design, storybook, deploy and objects, each at its default and each with the `/sdlc:setup …` command that changes it.
- **AC-002** Given config sets `review_rounds` 4, `approval` ml, the `dependencies` guard and team mode, then those rows show those values and are not marked default.
- **AC-003** Given config asks for advisory mode and the user hasn't accepted it yet, then the mode row shows `full` as the value, `advisory` as asked, and `pending`.
- **AC-004** Given a repo not set up for sdlc, then `scaffold.py settings` refuses (exit 2) with a message naming `/sdlc:setup`, not a traceback.
- **AC-005** `scaffold.py settings` writes nothing: config, lock and trust-anchor record are byte-identical after it.
- **AC-006** `/sdlc:setup settings` is in the setup command's argument hint and has its own branch that runs `scaffold.py settings` and changes a setting only through the matching `/sdlc:setup` subcommand.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_settings_menu.py › SettingsMenuTest.test_lists_every_setting_at_its_default | `python3 -m unittest discover -s tests -t tests -p test_settings_menu.py -k test_lists_every_setting_at_its_default` |
| AC-002 | tests/test_settings_menu.py › SettingsMenuTest.test_an_override_shows_its_value_not_the_default | `python3 -m unittest discover -s tests -t tests -p test_settings_menu.py -k test_an_override_shows_its_value_not_the_default` |
| AC-003 | tests/test_settings_menu.py › SettingsMenuTest.test_an_unaccepted_relaxation_shows_as_pending | `python3 -m unittest discover -s tests -t tests -p test_settings_menu.py -k test_an_unaccepted_relaxation_shows_as_pending` |
| AC-004 | tests/test_settings_menu.py › SettingsMenuTest.test_refuses_before_setup | `python3 -m unittest discover -s tests -t tests -p test_settings_menu.py -k test_refuses_before_setup` |
| AC-005 | tests/test_settings_menu.py › SettingsMenuTest.test_writes_nothing | `python3 -m unittest discover -s tests -t tests -p test_settings_menu.py -k test_writes_nothing` |
| AC-006 | tests/test_settings_menu.py › SettingsMenuTest.test_setup_command_offers_the_menu | `python3 -m unittest discover -s tests -t tests -p test_settings_menu.py -k test_setup_command_offers_the_menu` |

## Must never break

- A relaxing change made from the menu is still shown by the trust anchor and counts only after the user's reply: the menu never writes config itself.
- The agent can still never raise review rounds for an active feature: a menu answer isn't the typed command.
- Every existing `/sdlc:setup <name>` subcommand behaves as before.

## Out of scope

- A web or GUI editor (ruled out with the user).
- Menu entries for `commands`, `packages`, `areas`, `ci`, `rules` (edited by hand).

## Review

- **Recommended and chosen:** code, because `## Public Surface` isn't `- none` (a new command); chosen by the trigger list (low risk, not asked)
- **Verdicts:** built-in `code-review high --max-findings all` → `.sdlc/.work/findings/2026-12-01-m-setup-settings-menu/code-reviewer-r1.md` → FAIL — CR-1 to CR-7, CR-9 (bugs); round 2 → `code-reviewer-r2.md` → PASS (no high)
- **Fixed:** round 1: advisory rows reported unenforced approval and team (CR-1), objects ignored spec-backed repos and refused paths (CR-2, `objects_switch`), workbench rows (CR-3), per-setting value steps in the menu (CR-4), setup in progress reported (CR-5), an ignored review_rounds shown (CR-6), deploy `none` is the default (CR-7), spec 01 row SET-FR-062 (CR-8), the review_rounds `applies` note (CR-9), tests in `tests/test_settings_menu_r1.py`. Round 2 (the same class, "a row shows a value its reader doesn't honour", in more rows): every ignored config value is `invalid` and never the default (R2-1), the Definition of Done read as Ship reads it (R2-2), review_rounds not enforced in advisory (R2-3), a workbench app repo reports the workbench's checks, review rounds, team and Definition of Done marked `at` and its own design, storybook, deploy and objects, replacing round 1's refusal (R2-4, R2-7), guards as verify reads them (R2-5), the menu runs `scaffold.py review-rounds <n>` with the picked number (R2-6), deploy environments and runbook count (R2-8); tests in `tests/test_settings_menu_r2.py`.
- **Tickets:** R2-9, `tests/test_settings_menu.py` leaves two files unclosed (ResourceWarning) and imports `json` unused; the file is test-locked and it's not a behaviour bug.
- **Drift and manual checks:** setup none in the plugin's own repo, as in earlier features; `hosts/skills/setup/SKILL.md` regenerated by `hosts.py build`; `objects_switch` added (CR-2); round 1's tests and spec row added, two round-1 tests revised by round 2's decisions. Full suite 1089 OK on Python 3.10, `claude plugin validate .` passed, `hosts.py check` clean.
