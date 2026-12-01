`${CLAUDE_PLUGIN_ROOT}` is the sdlc plugin's folder. Claude Code fills it in; on other agents it stays as written, so use the installed plugin's folder instead: the one above this file that holds `scripts/` and `skills/`.

# Upgrade

Brings a project's scaffold from its `scaffold_version` to the installed plugin's version. Generic material (templates, stage rules, agent prompts) already updated with the plugin; this only patches what lives in the project.

```bash
$S status          # drift must be "behind"
$S upgrade-plan    # add / regenerate / replace / review / restore / template_gone / outside / retire + pending_migrations + old_features
```

`old_features` not empty (active features started under sdlc 1.x, which 2.0 can't run): stop before anything else. Name each and tell the user to finish it with sdlc 1.8.1, or archive it (`Status: done`), then upgrade; `$S set-version` refuses until none is left.

Summarize the plan for the user in a few lines (counts per bucket, each migration's summary). If a feature is mid-stage (a feature state file, `.sdlc/state/*.md` or the old `.sdlc/*/state.md`, with `Status: active` at Stage 2 or later, i.e. in Build, Review or Ship), recommend finishing it first; continue only if the user confirms. `--dry-run` requested → stop after the summary.

Clean working tree, then branch `sdlc/upgrade-<from>-<to>`. One commit per bucket.

0. **Add** (policy rules and guardrails new in this plugin version, and the invariants check for a repo with sdlc CI): `$S render <template> <path> --class <class>` for each; list them in the report. A new workflow under `.github/workflows/` is a new check for everyone: ask first, and on yes tell the user to make it a required check. One with `exists: true` means a file the plugin never wrote is in the way: show the user both and ask, never overwrite. If the user doesn't want a new one, `$S forget <path>` declines it for good.
1. **Regenerate** (generated files): `$S render <template> <path>` for each. No questions.
2. **Replace** (seeded, unedited, template changed): `$S render <template> <path> --class seeded --if-unchanged` for each. No questions; list them in the report.
3. **Review** (seeded, edited by the user): for each, show the user's file next to `$S preview <template>` and propose a merge that keeps their edits and brings in the new template's changes. The user picks, and only the user: ask (AskUserQuestion when you have it, otherwise end your turn with the question) and wait for the answer before any later step, the commit or the merge. Never pick "skip this time" yourself, even when the merge looks trivial:
   - **apply merge** → write it, then `$S record seeded <path> --template <template>`. For a guardrail (`.claude/hookify/sdlc-*.md`) you can't write it: the `sdlc-protect-guardrails-*` rules block Claude from editing the rules that constrain it, on purpose. Show the merged text and ask the user to apply it, then record it.
   - **skip this time** → leave it; it comes back next upgrade
   - **keep mine** → `$S forget <path>`: the plugin stops managing it for good, and future upgrades won't re-add it
4. **Restore** (seeded, deleted by the user): offer once; yes → `$S render … --class seeded`, no → `$S forget <path>`.
5. **Outside** (a recorded file that resolves outside the project, or into a `.git` folder, through a link): never rendered or deleted; tell the user it is skipped and why.
6. **Template gone** (the plugin no longer ships it): ask whether to delete the file; either way `$S forget <path>`.
6a. **Retire** (`.github/workflows/sdlc-invariants.yml`, once `sdlc-verify.yml` runs the check as its first step: [ADR 0035](../../../docs/adr/0035-ci-on-pull-requests-only.md)), after steps 2 and 3: `$S retire <path>`. No questions when its `state` is `unchanged` or `missing`; list it in the report. `verify_lacks_invariants` means the verify workflow wasn't brought up to date (review skipped or kept): leave the file, it comes back next upgrade. `edited`: show the user their file and ask; delete → `$S retire <path> --edited-ok`, keep → `$S forget <path>`. A required check named `sdlc invariants` must then be removed from branch protection, or PRs wait on it: tell the user.
7. **Conventions** (the plan's `conventions`: stack conventions Define rendered, whose template changed since): they are the user's, so never rendered over. Show each `diff` (their file against the new template) and offer to apply the hunks they pick; either way `$S conventions --seen <path>`, so the same change isn't offered again. An item with `error` (the lock's list malformed, the file not UTF-8 text, or an entry marked `one_deployable` on a template with no `backend/` paths, fixed by removing that field) is shown to the user as it is: nothing is applied and no `--seen` is run for it, so it comes back once fixed.
8. **Keyed merges:** re-run the `allowlist`, `gitignore` and (Claude Code) `enable-plugin` steps from `SKILL.md`; they only add what's missing, and `enable-plugin` adds to the file the repo's plugin keys already live in (`.claude/settings.local.json`, or `.claude/settings.json` once they're the team's; a `commit` in its result means the latter changed). Name any companion in its result that's new since the last version, in one line. If the plan's `agents` is `stale`, run `$S agents` to rebuild the `AGENTS.md` block; `error: …` names a Claude-only line in `CLAUDE.md` or a rule: propose rewording it, then run `$S agents`.
9. **Commands:** `$S contract`. A newly required command missing → propose it in `.sdlc/config.json` (diff, approved). Commands changed since setup → the CI workflow shows up under *replace* or *review* above (it's generated from them), and a changed command's old run no longer counts (`contract` drops it from `runs`). If `runs` lacks any command (changed, or the repo was set up before runs were recorded), run `$S run-commands` and report any under `not_runnable` to the user.
10. **Migrations**, in the order listed: read `${CLAUDE_PLUGIN_ROOT}/<path>` for each, apply its steps as diffs the user approves, then `$S migration <id> --applied`. Declined → `$S migration <id> --skipped "<reason>"`; it's never asked again unless the user runs upgrade with `--revisit` (`$S migrations --revisit` lists them).
11. **Version:** `$S set-version <plugin version> --min-plugin <highest min_plugin_version among applied migrations, if any>`.
12. Final commit, then merge the branch locally as in setup's `finalize`, without asking (once every question above has its answer).

Report: from → to, files per bucket, migrations applied/skipped (with reasons), anything left for review next time.
