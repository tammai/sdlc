---
type: gotcha
title: git names paths from the top in diff, from the current folder in ls-files
description: Why a package scope's untracked files were named in the wrong folder; run git at the repo top or join each output to the right base.
tags: [hooks, git, workbench]
updated: 2026-12-01
---

# git names paths from the top in diff, from the current folder in ls-files

## Symptom
In a separated workbench, the freshness hook took a package's tree in `myproj/apps/web/`. An untracked `apps/web/x.py` came out as `myproj/x.py`, and at Stop its reason read `myproj/apps/web/apps/web/x.py` (3.21.0 review, CR-04 and CR2-01).

## Cause
Run in a subfolder, `git diff --name-only` prints paths from the repo's top, while `git ls-files --others` prints them from the current folder. `verify_freshness.changed_since` joins both to `--show-toplevel`, which is right only when it runs at the top.

## Fix
Run these git calls at the repo's top (`scope_dir` gives a separated codebase's packages the codebase folder) and filter the files to the scope afterwards, or pass `--full-name` to `ls-files`.

## How to detect early
Test a scope whose folder isn't a repo's top with an untracked file in it, not only a tracked change.
