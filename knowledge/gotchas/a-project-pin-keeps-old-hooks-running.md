---
type: gotcha
title: A project-scope install keeps an old sdlc's hooks running
description: updating the user scope or running /sdlc:upgrade leaves a repo's pinned plugin version, and its hooks, in place
---

# A project-scope install keeps an old sdlc's hooks running

Claude Code records a plugin install per scope, each with its own version: user, and one entry per repo for `project` and `local`. `claude plugin update sdlc@sdlc --scope user` and `/sdlc:upgrade` (which updates the repo's files, not the plugin) leave a repo's `project` entry where it was, so sessions there still run that version's hooks. On this machine every Orca profile links `plugins/` and `security/` to `~/.claude`, so one pinned repo's hooks write the log every other session reads.

When a release changes hooks, update the pinned repos too: `claude plugin list` shows each scope's version, and `claude plugin update <plugin>@sdlc --scope project` run inside the repo moves it. A check that reads a log several sessions and versions write (`security/log.txt`) must attribute each line to the hook that wrote it, not trust the newest line.

Seen 2026-12-11: rustkey was pinned at 3.26.1, whose vendored security hook logged `no API credentials` after each commit, and `/sdlc:doctor` warned in all three repos on 3.29.0 that security-guidance had no credentials (fixed in 3.29.1).
