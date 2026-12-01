---
type: gotcha
title: CI checks out one commit, so nothing older is there to read
description: Why a test or a CI check that reads a feature's Base commit fails on GitHub Actions but passes locally.
tags: [ci, tests, git]
updated: 2026-11-29
---

# CI checks out one commit, so nothing older is there to read

## Symptom
A test that ran `git show <Base>:<file>` passed locally. On PR #160 it failed in CI with `fatal: invalid object name`. The reviewers found the same problem in the generated CI for user repos: the baseline waiver reads the baseline at a feature's `Base:`, so in a shallow checkout every waivable run failed closed.

## Cause
`actions/checkout` fetches only the commit under test (`fetch-depth: 1`) unless told otherwise. Base, the branch point and older tags aren't in the clone.

## Fix
- A plugin test that needs an older commit checks `git cat-file -e <sha>^{commit}` first and skips with the reason when it's missing. The check still runs locally.
- Generated CI that reads history asks for it: `fetch-depth: 0` on the checkout. `scaffold.py` adds it when the baseline lists a test, and always to the verify job that runs the invariants check; `sdlc-invariants` always has it.
- A CI check keeps failing closed when the commit is missing (`baseline_unchecked`): unread is not unchanged.

## How to detect early
Grep new tests and CI scripts for `git show <sha>:`, `rev-parse <sha>` or `merge-base`, and ask whether that commit exists in a one-commit clone.
