# Spec 05: Security

Security runs in two places. While code is written, Anthropic's `security-guidance` plugin, which setup turns on beside sdlc, warns on dangerous patterns and reviews every commit and push with a model ([ADR 0041](../adr/0041-security-guidance-from-upstream.md)); its turn-end review is off. In Review, a model security review of the feature runs when the change is **security-touched**: `Risk: high`, or the diff since `Base:` touches `areas.sensitive` or `areas.migrations`, recommended then and chosen by the user on M and L ([ADR 0020](../adr/0020-sdlc-2-slim-process-core.md)). sdlc's own hookify rules block secret values throughout, and its secrets guard keeps local `.env*` and `.dev.vars*` files out of chat ([spec 06](06-guardrails-and-conventions.md) GRD-FR-023).

**Entry points:** the security-guidance companion; hookify; Review (Stage 3) of the orchestrator · **Source:** `templates/project/config.defaults.json` (the companion and the default `areas`), `scripts/scaffold.py` (`enable-plugin`, `companion_env`), `scripts/doctor.py` (`check_security_guidance`), `hooks/pretooluse.py` and `hooks/git_commands.py` (Monitor), `skills/orchestrator/references/flow-review.md`, `review-brief.md`, `templates/project/rules/sensitive.md`, `templates/project/hookify/sdlc-secret-values.md`, `hooks/secrets_guard.py`

## User scenarios

1. **Risky edit.** When Claude writes code matching a known-dangerous pattern (e.g. `eval`, `innerHTML`, `pickle.loads`), then the security-guidance plugin adds a short warning to Claude's context.
2. **Commit.** When Claude commits or pushes, the plugin reviews the committed changes in the background and wakes Claude with findings; without credentials it skips, and `/sdlc:doctor` says so.
3. **Payments feature.** Given work touching payments, then it's at least M with `Risk: high`, and Review recommends the security review: a `code-reviewer` with the security brief and a dependency audit.

## Requirements

| ID | Requirement | Guarantee |
|---|---|---|
| SEC-FR-001 | Setup's `enable-plugin` turns on `security-guidance@claude-plugins-official` as a default companion (marketplace `anthropics/claude-plugins-official`) and writes `env.ENABLE_STOP_REVIEW = "0"` beside it in the same settings file, both recorded in the lock; `--remove` takes both back, keeping a value the user changed. Upgrade's keyed-merge step adds them to a set-up repo. | `[enforced]` test_scaffold › test_enable_plugin_writes_security_guidance_env_beside_it, test_removing_the_companion_env_keeps_a_value_the_user_changed |
| SEC-FR-002 | `/sdlc:doctor`'s `security-guidance` row: warn when the plugin is off for the repo, warn when it is on but its log's newest skip-or-review line in the last 300 is a skip (`no API credentials`; every session writes that log, so an older skip doesn't count, and a line an older sdlc's vendored hook wrote isn't the plugin's), ok otherwise. | `[enforced]` test_doctor › test_security_guidance_off_warns, test_security_guidance_on_without_credentials_warns, test_security_guidance_on_with_a_quiet_log_is_ok, test_security_guidance_reads_only_the_logs_newest_word, test_security_guidance_skips_a_vendored_copys_lines |
| SEC-FR-003 | A Monitor command that commits or pushes is denied: the plugin reviews commits and pushes after a Bash or PowerShell call, which Monitor would skip. | `[enforced]` test_workbench › test_a_monitor_command_cannot_commit_or_push |
| SEC-FR-004 | Context diet never marks `security-guidance` a duplicate of sdlc. | `[enforced]` test_context_diet › test_security_guidance_is_a_companion_not_a_duplicate |
| SEC-FR-006 | Writing a real-looking secret is blocked (file tools, notebook cells and Bash commands); editing sensitive files warns. | `[enforced]` test_guardrails › test_file_guardrails_on_write |
| SEC-FR-007 | Review recommends the security review when the change is security-touched (`Risk: high`, or the diff since `Base:` touches `areas.sensitive` or `areas.migrations`) or untrusted input reaches a shell, file path or database; S runs it, M and L choose (ORC-FR-036). It is one `code-reviewer` on `opus` (the model router enforces it), with the security-only brief (injection, authz, secrets, SSRF, XSS, unsafe deserialization, dependency risk, untrusted input reaching a shell, terminal, file path or database), dispatched with the other chosen reviews, plus the stack's dependency audit and the security-guidance plugin's findings in the session. Otherwise the security-guidance plugin is the security check (its pattern warnings and its review of every commit and push, ADR 0041); a default or high code review covers security basics. | `[instructed]` orchestrator: review, review-brief |
| SEC-FR-008 | Review's gate, when security-touched: no critical or high finding open, no secrets in the diff, results in the Security line of the `## Review` section of `docs/sdlc/changes/<feature>.md`; otherwise nothing to record beyond the hooks. | `[instructed]` orchestrator: review; rules/sensitive.md |
| SEC-FR-009 | **The trigger a script can read is enforced** (profiles draft SH-08): a security review fires on `Risk: high`, a changed path in `areas.sensitive` or `areas.migrations` (the plugin's globs plus the repo's additions), or when the code it adds registers an endpoint, writes SQL, touches auth (a login, session, token, cookie, password or permission check) or calls a shell or eval (`scripts/security_signals.py`, which reads added lines in code files, not tests or docs). `state.py advance <f> 4` from Build refuses on M and L while one fires, and `ship.py` refuses on every track while one fires and `.sdlc/.work/findings/<feature>/` holds no `security-r<N>.md` (`security_review_owed`). Not with `security-review` skipped. Only the user decides against one: a `no security review: <reason>` deviation. In a free-drive repo the same signals in the files a commit carries hold it for one review (GRD-FR-037). | `[enforced]` test_security_signals; test_free_drive › test_code_that_adds_a_query_asks_for_one_review_wherever_it_lives |

Removed by ADR 0041: SEC-FR-005 (the vendored hook's switches; the plugin's own README lists them) and SEC-FR-009 (sdlc's commit-review gate).

## Non-goals

- Deep vulnerability scanning, SAST/DAST suites, dependency monitoring (Anthropic's `claude-security` isn't bundled; see `skills/orchestrator/references/integrations.md`).
- The plugin's own behaviour (its rules, reviews, switches and credentials): upstream's, not tested here.

## Known gaps

- The default `token` globs leave design-token stylesheets and DTCG files out (`tokens.css`, `tokens.dtcg.json`; test_project_templates › test_sensitive_defaults_flag_auth_tokens_not_design_tokens), but a design token kept in code (`tokens.ts`) still reads as sensitive and fires the security review.
- Whether a change is security-touched comes from `Risk:` in the state file, which the agent being reviewed can write (the trust anchor reports a lowered `Risk:`), and from the areas. The plugin's default areas always apply and the config can only add to them, so they can't be narrowed, but a project-specific sensitive path the defaults miss gets no model review unless it is added to `.sdlc/config.json`.
- On M and L the security review is the user's choice: a security-touched change whose review the user declines rests on the plugin's commit and push reviews.
- A user who turns the companion off, or whose credentials don't reach it, has only sdlc's Review, the hookify secret rules and the secrets guard; doctor shows it, nothing blocks.
- The plugin reviews every commit, not only security-touched ones (ADR 0041's cost); `ENABLE_COMMIT_REVIEW=0` in the settings' `env` turns that off.
