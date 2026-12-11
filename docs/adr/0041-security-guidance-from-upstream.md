# ADR 0041: The security hooks are Anthropic's security-guidance plugin, not a copy in sdlc

- **Status:** Accepted, 2026-12-11. Supersedes [ADR 0019](0019-model-security-review-only-for-security-touched-work.md); amends [ADR 0015](0015-prove-only-where-it-pays.md) (the commit review) and [ADR 0030](0030-modes-and-skips.md) (what `skip security-review` turns off).
- **Deciders:** Tâm Mai, after the PR #199 smoke test.

## Context

sdlc carried a patched copy of security-guidance's hooks (`security_reminder_hook.py`, `llm.py`, `review_api.py`,
`ensure_agent_sdk.py` and their modules, about 8,000 lines) with four layers: pattern warnings on edits, a model
review at each turn's end, a model review of each commit, and one of each push. sdlc's patches gated the turn-end
and commit reviews to security-touched features (ADR 0019) and let a workbench review the app repo a turn edited.

- **The model reviews overlap sdlc's own.** Since ADR 0019 the turn-end and commit reviews run only where the
  orchestrator's Security review also fires (`Risk: high`, `areas.sensitive`, `areas.migrations`). That review runs
  in the session, on the top tier, with a verdict the round cap and the trust anchor read; the hook's runs beside it.
- **They need credentials of their own and skip in silence without them.** The hooks call the model themselves, with
  an API key, the token Claude Code hands a signed-in user's hooks, or a Claude apps gateway. On the maintainer's
  machine none reached them: the log holds 458 skips since 2026-12-08 and not one review, while `/sdlc:doctor` showed
  the reviewer environment as ok, since it only checked that the venv existed.
- **The copy drifts.** Upstream (2.0.24) has since added a search of commits for live keys, per-layer switches, and
  credential handling for claude.ai tokens; NOTICE.md records the parts not taken. Every sync re-applies sdlc's patches.
- **The push review is the one layer nothing else covers:** commits made outside an sdlc feature.

## Decision

1. **Remove the vendored hooks.** `hooks/` keeps only what sdlc's own code uses: `git_commands.py` (pretooluse keeps
   commits and pushes off the Monitor tool, where the upstream review would miss them) and the command parsing in
   `reporesolve.py` (`sdlc_layout` finds the repo a Bash call acts on). `sg-python.sh` stays the launcher for every hook.
2. **Setup turns on `security-guidance@claude-plugins-official` as a default companion**, in the same settings file
   and with the same `--remove` as the other companions. Upgrade's keyed-merge step adds it to set-up repos.
3. **Its turn-end review is off by default:** the companion entry carries `env: {"ENABLE_STOP_REVIEW": "0"}`, which
   `enable-plugin` writes beside the plugin key and `--remove` takes back unless the user changed it. sdlc's Review
   covers security-touched work, and a model call at every turn's end on every change is what ADR 0019 removed.
   Pattern warnings, the commit and push reviews and the key search stay on, upstream's defaults.
4. **`/sdlc:doctor` checks the plugin**: off for the repo → warn; on, but its log's newest word is a skip for want of credentials (not a review that ran; every session writes that log) → warn,
   naming upstream's Credentials section; else ok.
5. **`skip security-review`** skips only the Review phase's security review. The upstream plugin has its own switches
   (`ENABLE_CODE_SECURITY_REVIEW=0` and the rest), which sdlc doesn't set.

## Consequences

- About 8,000 vendored lines, the Agent SDK venv sdlc built, smoke part F and the tests of the patched hooks are gone.
- Every commit and push gets a model review when credentials reach the plugin, inside a feature or not, and not only
  for security-touched ones: more reviews than ADR 0019's gate allowed, each one call. A repo that wants fewer sets
  upstream's `ENABLE_COMMIT_REVIEW=0` in its settings.
- Lost: the turn-end review's early finding during Build on a security-touched feature (Review still runs before
  Ship), sdlc's commit gate (one review per review-ready diff inside a feature) and the workbench app-repo routing.
- A user who doesn't take the companion has only sdlc's in-flow Security review and its hookify secret rules.
- A missing credential shows in doctor instead of nowhere.
