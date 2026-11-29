# Todo

## Open
- [ ] Plan approval in nested repos (2026-11-25-m-approval-hardening, review rounds 3–6): a nested repo's feature records into the session repo's store by its bare name, so namesakes in the two repos share one approval; and from a session started in the outer repo the hook never lists a nested repo's waiting features, so they can't be approved there (R4-5, pre-existing). Per-repo keys were tried and dropped: they broke typed approval, dialog matching and 3.16 records (2026-11-25)
- [ ] Plan approval records are agent-writable (2026-11-25-m-approval-hardening): a file-tool and shell-text guard on `approvals.json`, `asked.json` and `guarded.json` was tried for four review rounds and dropped, each round finding new spellings (globs through links, dangling symlinks, PowerShell wildcards). A real fix needs a store the agent can't reach (plugin data) or a state check, not a text guard (2026-11-25)
- [ ] Plan approval leftovers (code review r7 of 2026-11-25-m-approval-hardening, low): a downsize between two tracks the policy covers (L→M under ml, L→S under always) never lowers the `Approval floor:`, so after the policy is relaxed the feature still waits at its old size; in advisory mode `scaffold.py approval` reports an effective policy nothing enforces (pre-existing); `asked.json` shows as untracked in an app repo whose existing `.sdlc/.work` isn't git-ignored (pre-existing) (2026-11-25)
- [ ] Guarded changes: a git-ignored lint config or manifest, or a change to `.gitignore` / `.git/info/exclude` that hides one, isn't seen; seeing it means listing ignored files, an open set (left out of 2026-11-25-m-guarded-changes-hardening) — push security review of PR #139 (2026-11-24)
- [ ] A baseline waiver (Ship and CI) matches short names loosely, waives a non-test failure (coverage) beside a listed test failure, and can't see tests a fail-fast run skipped; documented in Limitations — code review of 2026-11-25-m-brownfield-ci-baseline (2026-11-25)
- [ ] The trust anchor watches only `.sdlc/baseline.md`: a failing test added to a baseline config's `baseline` moved elsewhere gets no notice. Ship waives only what that file listed at `Base:`, but CI's growth check (`invariants.py check_baseline`) and its waiver read the file as it is now. Code review r1 of 2026-11-26-s-ship-baseline-config-path (2026-11-26)
- [ ] CI's growth check (`invariants.py check_baseline`) reads any `git show <base>:<path>` failure as "no baseline at the base yet" and passes: a base missing from a shallow clone, or a git error (dubious ownership), skips it. Security review r2 L3 of 2026-11-26-s-ci-baseline-path, pre-existing (2026-11-27)

- [ ] `/sdlc:code-health` leftovers (reviews of 2026-11-29-l-health-check, low):
  - A stale-reference lead reveals whether a folder outside the repo exists (`x/..`).
  - A shorter block shared with a third place can miss that place.
  - Two runs on one day can pick the same report name.
  - The `links` list (up to 10,000) goes whole into every agent's prompt.
  - The duplicate index can reach about 1.3 GB at its 2,000,000-line budget. (2026-11-29)

- [x] CH-2: the Stage-3 commit review runs `git show` per done feature per sha, twice (hooks/sdlc_review_gate.py:51-80, 327-329), about 200 git processes per commit; call `_active_features` once and check only features whose state file the commit touched — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-4: `state.py slice start B1` refuses a `**B1**` backlog row that backlog.py accepts; three copies of the table scan (scripts/state.py:216-253, scripts/backlog.py:22-45) → one row iterator — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-5: the stage numbers 1/4/5/8 in flow.md's state template (skills/orchestrator/references/flow.md:87-91), ORC-FR-013 and spec 12 (plus spec 12's dropped Build field) → 1-4 as state.py writes — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-6: "Model selection" points at a SKILL.md section gone since 2.0, in ~10 files (knowledge/conventions/model-tiers-by-name.md, .claude/rules/skills.md, commands/code-health.md, commands/review-pr.md, hooks/model_router.py, …); restore the heading or repoint to flow.md's Models bullet — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-7: ci.yml has no concurrency group, so superseded PR runs keep running; add one that cancels in progress on pull_request only — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-8: the stepper re-reads every state file on every tool call (plugins/sdlc-stepper/hooks/register.tsx:61-99); sort by mtime and stop at the first match, or cache by path and mtime — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-9: core/rule_engine.py:251-269 re-reads the whole transcript per transcript condition; cache it per evaluate_rules run — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)
- [x] CH-10: a parity test for the failing-test parser copied between scripts/ship.py:246-301 and templates/project/ci/invariants.py:263-317 — code health, report .sdlc/.work/code-health/2026-11-29.md (2026-11-29)

- [ ] Code-health fixes leftovers (reviews of 2026-11-29-l-code-health-fixes, low):
  - The project's security guidance can close its own `</project-security-guidance>` tag in the investigate prompt (SEC-3).
  - When the host hook's deadline cuts one script, the scripts after it still run but their output is dropped (SEC-4).
  - `capabilities.committed` reads the file on disk when git can't run (CR-4).
  - Stricter answers to odd inputs: `stage_of` reads the first `Current:` line, `ui_globs` refuses a `null` config, and hookify runs with `CLAUDE_PLUGIN_ROOT` unset (CR-6).
  - A per-process state cache would replace the withdrawn header-only read (CH-3).
  - The vendored `TestRunHttpMessages` subclass should go upstream (CH-11).
  - Spec 11 says Codex 0.162 was tested; other records say 0.154.0.
  - B8 skipped some test merges on judgment: the spelling loops, `pre`/`pre_hook`, and two medium-rated workbench pairs. (2026-11-29)

## Done
- [x] Baseline path leftovers: CI reads config's `baseline` by Ship's rules, and both refuse a path out of the repo or a link (2026-11-26-s-ci-baseline-path)
- [x] Verify names every `Base:` it can't use in one run; the root's drift still waits until they're fixed (2026-11-26-s-verify-every-base)
- [x] `scan_errors` is tested through `drift()` with diff_stats' own flag for a branch line sdlc leaves alone (code review r5 of 2026-11-26-s-drift-from-fork-point)
- [x] Drift after a rebase onto, or a merge of, a newer main: Troubleshooting R16a says how to move `Base:`; verify doesn't guess the fork point, since its refs are the agent's to move (2026-11-26-s-drift-from-fork-point)
- [x] Drift after a rewritten history or another branch checked out: verify refuses a `Base:` HEAD doesn't descend from (2026-11-26-s-drift-base-not-ancestor)
- [x] `verify.py` crashed with a traceback when `Base:` isn't in the clone: it now refuses with `base_missing`, naming it (2026-11-26-s-verify-missing-base)
- [x] `ship.py --waive-baseline` reads config's `baseline` as CI does; a moved baseline counts only as it was at `Base:` (2026-11-26-s-ship-baseline-config-path)
- [x] UI evidence and checks leftovers: app repo globs, git failure as not checked, deletions documented, profile and checks as two questions (2026-11-25-m-ui-evidence-leftovers)
- [x] Brownfield: the generated `sdlc-verify.yml` failed every PR while the baseline listed a failing test — the test step waives listed failures through invariants.py --baseline-tests (2026-11-25-m-brownfield-ci-baseline)
- [x] Approval policy: a direct edit of `Track:` at Define gets an M past `approval: ml` — fixed by the state file's `Approval floor:` line (2026-11-25-m-approval-hardening)
- [x] Approval policy: `approval()` reads HEAD's config until the trust anchor's record carries `approval` — no change: about 17 ms, once per session until the first turn end; `scaffold.py approval` reports what the session's scripts read (2026-11-25-m-approval-hardening)
- [x] Approval policy: a feature re-created under the same name inherits the old approval — `state.py new` clears it (2026-11-25-m-approval-hardening)
- [x] Plan approval in a workbench session started in an app repo — the question is recorded when the feature waits at the workbench (2026-11-25-m-approval-hardening)
- [x] Guarded changes hardening and leftovers: dependency sources, more suppressions and manifests, a plain move, an unreadable Base manifest, what an Allow covers, errors as not checked (2026-11-25-m-guarded-changes-hardening)
