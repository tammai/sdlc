---
type: index
title: Knowledge map
description: Entry point. Read this, then open only the docs relevant to the task.
---

# Knowledge map

One line per doc: path — what it answers (≤12 words). Keep this file under ~80 lines; split into `<folder>/index.md` files when it grows.

## Conventions
- [conventions/model-tiers-by-name.md](conventions/model-tiers-by-name.md) — why skills name tiers (sonnet/opus), never "most capable"

## Decisions
- [../docs/adr/README.md](../docs/adr/README.md) — the plugin's ADRs live in docs/adr, not here

## Gotchas
- [gotchas/crlf-checkout.md](gotchas/crlf-checkout.md) — exact-match edits fail on Windows checkouts with CRLF
- [gotchas/windows-stdout-encoding.md](gotchas/windows-stdout-encoding.md) — why scripts crash printing non-ASCII on Windows; write UTF-8
- [gotchas/windows-bash-is-wsl.md](gotchas/windows-bash-is-wsl.md) — why a bare "bash" subprocess runs WSL on Windows
- [gotchas/ci-checkout-has-one-commit.md](gotchas/ci-checkout-has-one-commit.md) — CI checks out one commit: a test or check reading Base or older commits must skip or fetch
- [gotchas/windows-refused-loopback-waits-2s.md](gotchas/windows-refused-loopback-waits-2s.md) — a closed local port takes 2 s to refuse on Windows; probe briefly
- [gotchas/windows-file-writes.md](gotchas/windows-file-writes.md) — os.access ignores ACLs, atomic replace drops owner/ACL/links, OS locks don't cross WSL
- [gotchas/hook-inputs.md](gotchas/hook-inputs.md) — failed Bash is PostToolUseFailure; Post cwd is after the command; task notices fire UserPromptSubmit
- [gotchas/repo-config-is-untrusted.md](gotchas/repo-config-is-untrusted.md) — no-question actions take inputs from the plugin, never repo config
- [gotchas/subagents-cant-run-skill-commands.md](gotchas/subagents-cant-run-skill-commands.md) — a subagent skips "run /<skill> <command>"; give it a script or the reference file
- [gotchas/hooks-read-command-text.md](gotchas/hooks-read-command-text.md) — commit review needs `git commit` visible; don't widen command parsers; hookify regexes read quoted text
- [gotchas/host-hook-answers.md](gotchas/host-hook-answers.md) — Antigravity denies on `{}`; Cursor allow skips approval; headless Cursor skips Stop
- [gotchas/rendering-svg-diagrams.md](gotchas/rendering-svg-diagrams.md) — how to render and check a hand-edited docs diagram
- [gotchas/frontmatter-colon-breaks-yaml.md](gotchas/frontmatter-colon-breaks-yaml.md) — why a colon in a description drops agent metadata
- [gotchas/fake-plugin-root-in-tests.md](gotchas/fake-plugin-root-in-tests.md) — scripts import siblings by __file__: tests fake the plugin root
- [gotchas/headless-plugin-tests.md](gotchas/headless-plugin-tests.md) — Git Bash path conversion; a run's own prompt lifts planted hook state
- [gotchas/cloud-sessions-see-only-committed-files.md](gotchas/cloud-sessions-see-only-committed-files.md) — cloud sessions never reach settings.local.json or install a repo's plugins
- [gotchas/hooks-module-validator-and-test-kit.md](gotchas/hooks-module-validator-and-test-kit.md) — sdlc-stepper: top-level $ helpers, TypeScript 7; a short window hides the band; positioned layers; tmux check
- [gotchas/a-commit-cant-record-its-own-id.md](gotchas/a-commit-cant-record-its-own-id.md) — record a part done before its commit, not its hash after
- [gotchas/a-mode-named-only-by-its-script.md](gotchas/a-mode-named-only-by-its-script.md) — say what a typed request does, not only the script and flag
- [gotchas/state-format-change-needs-marker-and-cache-clear.md](gotchas/state-format-change-needs-marker-and-cache-clear.md) — a changed field meaning needs a new Process marker; clear runtime caches
- [gotchas/zsh-does-not-split-a-command-variable.md](gotchas/zsh-does-not-split-a-command-variable.md) — `S="python3 x"; $S` fails in zsh; use a function
- [gotchas/macos-stock-bash-and-no-timeout.md](gotchas/macos-stock-bash-and-no-timeout.md) — bash 3.2 has no EPOCHREALTIME; a Mac has no timeout binary
- [gotchas/review-refuses-heredocs-so-helpers-read-a-file.md](gotchas/review-refuses-heredocs-so-helpers-read-a-file.md) — a script run in Review takes a file the Write tool made, not stdin
- [gotchas/question-tool-answer-is-not-a-prompt.md](gotchas/question-tool-answer-is-not-a-prompt.md) — gates trust an AskUserQuestion answer only via user_answer.py's Pre record; 12-char headers; one answer per question
- [gotchas/rebased-changelog-lands-in-a-released-section.md](gotchas/rebased-changelog-lands-in-a-released-section.md) — a rebase can move an Unreleased note under a released version
- [gotchas/review-budget-kills-the-suite-here.md](gotchas/review-budget-kills-the-suite-here.md) — in Review the full suite dies at 120 s here; run it in Build or Ship
- [gotchas/reviewers-are-read-only.md](gotchas/reviewers-are-read-only.md) — a fact a review needs from a script goes in its prompt
- [gotchas/text-guards-dont-converge.md](gotchas/text-guards-dont-converge.md) — a command-text guard on an agent-writable record never converges; cut scope
- [gotchas/git-paths-from-a-subfolder.md](gotchas/git-paths-from-a-subfolder.md) — diff names paths from the top, ls-files from the cwd: run git at the top
- [gotchas/a-pending-relaxation-compares-to-the-accepted-value.md](gotchas/a-pending-relaxation-compares-to-the-accepted-value.md) — a loosening setting holds the accepted value, not the default, until replied
- [gotchas/harness-prompt-outweighs-project-text.md](gotchas/harness-prompt-outweighs-project-text.md) — project text loses to the harness or a busy phase: check it in code
- [gotchas/a-project-pin-keeps-old-hooks-running.md](gotchas/a-project-pin-keeps-old-hooks-running.md) — a repo's project-scope install keeps old hooks; update each scope
- [gotchas/stacked-prs-close-when-their-base-is-deleted.md](gotchas/stacked-prs-close-when-their-base-is-deleted.md) — merging a stack's bottom with --delete-branch closes the next PR
- [gotchas/claude-code-tools-vary-by-build.md](gotchas/claude-code-tools-vary-by-build.md) — 2.1.346 has no Grep tool, refuses preview: name the fallback first

## Runbooks
- [../docs/runbook.md](../docs/runbook.md) — maintainer procedures: releases, smoke test, phase rules, scaffold internals
- [../docs/wiki/README.md](../docs/wiki/README.md) — user docs live in docs/wiki, published to the GitHub wiki

## Features
-
