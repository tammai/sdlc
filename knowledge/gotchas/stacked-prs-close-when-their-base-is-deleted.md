---
type: gotcha
title: A stacked pull request closes when its base branch is deleted
description: Merging the bottom of a PR stack with --delete-branch closed the next PR; point each at main first, or merge the top one alone.
tags: [github, release]
updated: 2026-12-23
---

# A stacked pull request closes when its base branch is deleted

## Symptom
Five PRs were stacked, each based on the branch below (2026-12-23). `gh pr merge 269 --merge --delete-branch` merged the bottom one into `main`, and GitHub **closed** #270, whose base was the deleted branch. The next merge put #271 into #270's branch, not `main`, and deleting that branch closed #273.

## Cause
`gh pr merge --delete-branch` deletes the head branch through the API. A PR whose base is that branch isn't moved to `main`: it is closed, and a closed PR whose base is gone can't be reopened.

## Fix
- The top branch of a stack holds every commit. Point that one PR at `main` (`gh pr edit <n> --base main`), wait for CI and merge it alone. This is how the five landed, through #274.
- Or, to keep one merge per PR: before each merge, `gh pr edit <next> --base main`, then merge without `--delete-branch` and delete the branches at the end.
- Leave a comment on each closed PR saying which PR carried its commits.

## How to detect early
After the first merge of a stack, `gh pr view <next> --json state,baseRefName` before going on.
