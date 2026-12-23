# Limitations

## What is machine-checked, and what isn't

Most gates are instructions plus your approval. These are enforced by code:

| Checked by machine | By |
|---|---|
| Each acceptance test recorded failing before its code; plan drift | `verify.py` |
| Test freshness in Review; Review's command limit (120 s, or config `review_budget`) | Hooks |
| Undeclared public surface | `diff_stats.py --plan` |
| Subagent model rules | Model router |
| Leaving Review only on a passing full run with no unwaived `VERDICT: FAIL` | Trust anchor |
| A security review that fires on `Risk: high`, a sensitive or migration path, or added code that registers an endpoint, writes SQL, touches auth or calls a shell has its report before Ship | `ship.py`, `security_signals.py` |
| Uncommitted work from before the session isn't removed by `rm -r`, `git reset --hard` or `git clean -f` without your answer | `work_loss.py` |
| Your guardrails | hookify |

**Not** machine-checked: which code and UI reviews run is the agent's judgment (yours where you pick), and so is a security review for input that reaches a shell, path or database in a way no pattern reads. An S change whose recommendation is none gets no reviewer.

## Known gaps

- **The guided profile is mostly instruction text, and untried with a real non-programmer.** Code holds three things (a security review that fires must run, no third review round, a security finding left after the closing check is cut). Plain words, the one question, the cross-user data test and the launch list are what the agent is told ([ADR 0050](../adr/0050-the-guided-profile.md)).
- **The security signals read one added line by pattern.** A route registered in a way no pattern knows is missed; a build script's `child_process` fires.
- **Freshness detection is heuristic.** It catches edits by any tool and filtered runs (file, name or package arguments), but not every possible filter, and not `.only` inside a test file (a guardrail warns on that instead).
- **A workbench's read-only guard stops mistakes, not a determined agent.** The guard reads command text, and the read-only watch behind it keeps its baseline and marker outside the agent's view only by name: an agent set on it can spell around the text check, remove or rewrite those files, feed the watch a fake event, or forge `refs/remotes` so a local commit looks pushed. The same goes for the guard's reading of a shell command: it denies the syntax it knows it reads differently from the shell, but a determined spelling (ANSI-C quoting as an argument, a substitution split by quotes, an array subscript evaluated as arithmetic) can still get a write past it; the watch reports what changed afterwards. Treat it as a seatbelt; keep another team's repos protected on their remote (branch protection, no push rights).
- **A git worktree inside the project is its own project to the hooks.** A call made in a linked worktree of the project's repo (`git worktree add`, a Claude Code worktree under `.claude/worktrees/`) is gated by that worktree's features and config, not the main checkout's, so a feature active only in the main checkout (uncommitted there) doesn't hold a session working in a worktree. An agent could create a worktree itself to step out from under such a feature; the hooks see only worktrees git registered, not a hand-made `.git` file.
- **Modes and skips are protected by notice, not by lock.** A move to advisory or a newly skipped step counts only after the trust anchor showed it and you replied, or once it is committed in any checkout with no local record (a fresh clone, a new worktree); an agent that commits the change and removes the record (`.sdlc/.work/trust-anchor.json`) still gets it honoured, visibly in git history, and one that writes an accepted entry straight into that record gets it honoured with nothing in git ([ADR 0030](../adr/0030-modes-and-skips.md)).
- **The test lock is protected by notice in the session, and CI can't tell a rewritten one.** The trust anchor shows a line removed from the state file's `## Test lock`, or a locked test's hash changed there; an agent that also edits the anchor's record (`.sdlc/.work/trust-anchor.json`) gets past it. CI reads the lock from the committed state file, and a feature usually lands in one commit, so a hash written over the original before that commit passes CI.
- **Plan approval is protected by notice, not by lock.** Under config `approval`, `state.py advance 2` waits for an approval recorded in `.sdlc/.work/approvals.json`; an agent that writes an entry there itself gets past it, as with the other records under `.sdlc/.work/`. The same goes for an edit that removes the state file's `Approval floor:` line as well as lowering `Track:`. A move to fewer stops (`ml` → `high-risk`), or a guard turned off in `guards`, is honoured without a notice the same way a mode or skip is: committed with the trust anchor's record removed, or written as accepted into that record ([ADR 0031](../adr/0031-approval-policy.md)). Headless Cursor sends no prompt event, so a typed `approve <feature>` can't reach it there. A feature in a repo nested inside the session's is approved as `approve <nested path>/<feature>`. No store the agent can't write exists without a second process, so this stays a notice-level protection. Queue approvals (spec 14, `Q-<n>` in the same store) are the same. With a control app registered (config `control_app`, CLP-FR-014), only the app's record of the owner's click counts, kept outside the repo; it is as strong as the OS user's files, since a process the agent starts runs as the same user.
- **Guarded changes are caught at verify, not at the edit, and read by name rules.** With `guards.dependencies` or `guards.lint_config` on, the edit or install itself goes ahead; verify (and so the part's commit, Review and Ship) waits for your Allow. TOML, YAML and `go.mod` manifests are read by a simple name rule that may flag a line that isn't a dependency; suppressions are counted per file, so swapping one for another of the same kind isn't flagged. A typed `allow` allows every item the last verify listed for the one feature waiting, which may include items you haven't read yet; the dialog allows only the items its question names. The allow record (`.sdlc/.work/guarded.json`) is agent-writable like the others; the allowed items reach the Gate log at Ship. Git-ignored files count by name when written since the feature's Base (by their time, which the agent can set), whatever rule hides them, or when git didn't ignore them at Base (a reordered `.gitignore` line or a deleted `!` negation); a wholly ignored folder counts the same way when it holds such a file, or when a `.gitignore` line added in the feature hides it. `.git/info/exclude` and your excludes file have no Base, so an older file they newly hide counts only by its time. Dependency and build folders (`node_modules`, `vendor`, `.venv`, `dist`, `build`, `target`) count only through such a new line, or when git didn't ignore them at Base, since an install rewrites them.
- **A baseline waiver sees only the tests that ran.** `ship.py --waive-baseline`, `state.py advance --waive-baseline` and the brownfield CI step (`invariants.py --baseline-tests`) match the failures a run names. When a baselined failure stops the run early, the tests after it never run and can't fail. That happens with a fail-fast flag (`pytest -x`, `jest --bail`, `go test -failfast`), or with several commands (chained with `&&` or `;`, or on separate lines), since the step stops at the first that fails. Keep the test command one runner without fail-fast while the baseline lists a test. (A short name that matches two listed tests, and a coverage threshold missed beside listed failures, are refused, not waived.)
- **Generated CI is GitHub Actions only.** On other CI systems, run the commands from `.sdlc/config.json` yourself.
- **Generated CI checks pull requests, not main.** A direct push to main runs nothing, and a PR merged after main moved under it was tested only as its branch was. A change to markdown alone runs no verify, so a test that reads markdown doesn't run for it. `ci.on_push` and `ci.skip_paths: []` turn each back on ([ADR 0035](../adr/0035-ci-on-pull-requests-only.md)).
- **Windows:** Claude Code runs commands in Git Bash, so project commands must work there. Generated CI runs every step with `shell: bash`.
- **Outside services aren't bundled** (GitHub MCP, Linear, Sentry, Vercel, Playwright, …). Phases that would use one say which to add (`skills/orchestrator/references/integrations.md`). Anthropic's `claude-security` plugin isn't bundled (its license reserves all rights); install it separately for deep scans.

## Other coding agents

Codex, Cursor and Antigravity are **only partly tested**: setup has run in each, plus a Claude Code join after Codex, and the hooks were smoke-tested in each (a stale Stage 3 Stop kept the agent going; a hookify rule denied `rm -rf`), but nobody has run the phases there yet.

| | Claude Code | Codex · Cursor · Antigravity |
|---|---|---|
| Skills, commands as skills (`start`, `setup`, `upgrade`, …) | ✅ | ✅ (not the context diet) |
| Policy rules | ✅ | ✅ via `AGENTS.md` |
| Freshness, trust anchor, hookify, review rounds (`review_rounds`), read-only watch (`read_only_watch`), plan approval (`plan_approval`), guarded changes (`guarded_changes`) hooks | ✅ | ✅ (Codex: after you trust them in `/hooks`) |
| Role, model, prove-budget, stuck turn, user answer (an AskUserQuestion answer lifting a gate: type the phrase instead), memory sync, session status | ✅ | ❌ |
| Subagent role guarantees | ✅ enforced | Instructions only |
| `sdlc-extras` | ✅ | ❌ |

- **Headless Cursor sends no turn-end events.** `cursor-agent -p` (2026.11.05) registers `beforeSubmitPrompt` and `stop` but never fires them, so the review-cap lift, the freshness check and the trust anchor's turn-end check don't run in a headless Cursor run; its per-call checks do. The interactive app is unchecked.
- **Codex started from a Claude Code session** inherits that session's `CLAUDE_*` variables; the hooks drop `CLAUDE_PROJECT_DIR` and judge the repo Codex works in (checked live with Codex 0.154). Codex runs the sdlc version it cached at install: after updating sdlc, refresh it with `codex plugin add sdlc@sdlc`.

More: [spec 11](../specs/11-multi-agent.md).

## Tested versions

From the release notes' smoke-test lines. Newer versions haven't been checked.

| Agent | Checked on | What ran | Release notes |
|---|---|---|---|
| Claude Code | 2.1.318 to 2.1.329 | Full smoke test (A–H) on 2.1.318–2.1.322; later releases ran only the parts they changed, on macOS and Windows 11 | 3.2.0, 3.2.1, 3.6.0, 3.13.1, 3.15.0, 3.17.0 |
| Codex | 0.154.0; 0.162 | Setup and a Claude Code join (smoke test J) on 0.154.0; the hooks' smoke test (spec 11) on 0.162, on Windows and in WSL | 3.2.0, 3.2.1 |
| Antigravity CLI | 1.0.16 and 1.5.1 | Setup and a Claude Code join (smoke test J) | 3.2.0, 3.2.1 |
| Cursor | cursor-agent 2026.10.22 (WSL); 2026.11.22 (Windows, headless) | Installs with its hooks registered (1.8.1); the hooks' smoke test (spec 11), not the phases; on Windows a hookify rule denied `rm -rf` (3.15.0); the desktop app wasn't checked | 1.8.1, 3.15.0 |
| Windows (any agent) | Windows 11, 2026-11-23 and 2026-11-25 | Claude Code headless: smoke tests A–H and K (3.15.0), then A+B, G and K (3.17.0) | 3.15.0, 3.17.0 |

Codex releases before 0.141.0 install the plugin but run no plugin hooks, as reported by another plugin's tests (microsoft/TokenEconomizer).
