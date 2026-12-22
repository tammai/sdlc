---
name: commit-push-pr
description: Commit, push, and open a PR
---

## Context

- Current git status: run `git status`
- Current git diff (staged and unstaged changes): run `git diff HEAD`
- Current branch: run `git branch --show-current`

## Your task

Based on the above changes:

1. Create a new branch if on main
2. Create a single commit with an appropriate message
3. Push the branch to origin
4. Create a pull request using `gh pr create`

Each step needs the one before it, so run them in order and stop at the first that fails. Do nothing beyond these steps. End with the PR's URL, or what failed.
