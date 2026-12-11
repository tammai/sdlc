# ADR 0035: Generated CI runs on pull requests only, once per change

- **Status:** Accepted, 2026-12-01. Amends [ADR 0002](0002-record-the-repos-own-commands.md)'s generated CI.
- **Deciders:** Tâm Mai.

## Context

Generated CI ran two workflows, `sdlc verify` and `sdlc invariants`, on every pull request and again on every push to
`main`. Measured over 30 days (2026-11-01 to 12-01) on two private repos set up with sdlc, that spent about 1,030
billed minutes of GitHub's 2,000 free ones a month:

- every merged PR ran both workflows twice: once on the PR and once on the push its merge made, which checks the
  code the PR run had just passed (thoi: 342 of 856 minutes were verify on push);
- the invariants job takes seconds but is billed as a whole minute each run (thoi: 173 billed minutes for 11 used);
- a change to markdown alone ran the full install, lint, typecheck, build and test;
- no dependency was cached, and a Go module outside the root lost setup-go's default cache (its `go.sum` wasn't found);
- the contract check compiled `oasdiff` from source on every pull request, contract change or not.

The agent stops at the PR and the user merges, one PR at a time, so `main` rarely moves under an open PR.

## Decision

- `sdlc-verify.yml` runs on `pull_request` and `workflow_dispatch`. Pushes to `main` are added by `ci.on_push: true`,
  and on their own while another workflow in the repo starts on verify's run (`workflow_run` naming `sdlc verify`),
  since a pull request's run never starts it for `main`.
- The whole-repo verify job runs the invariants check as its first step, on one runner (a Linux one when the matrix
  has one), with the full history it compares. `sdlc-invariants.yml` stays for repos without that job: their own CI
  beside sdlc's check, a `large` monorepo's per-package workflows, a workbench. Upgrade lists it under a new `retire`
  bucket, and `scaffold.py retire` deletes it only once the verify workflow on disk runs the check, and an edited one
  only on the user's word.
- `ci.skip_paths` (default `**/*.md`) names changes that run nothing; the sdlc records (`.sdlc/**`, the docs folder's
  `changes/` and `intents/`, the configured baseline) are always re-included, since the invariants check reads them.
  `[]` turns the filter off, for a repo that makes the checks required.
- Dependencies are cached: setup-node's cache for the one package manager its lockfiles name (after `corepack enable`
  for pnpm and yarn), setup-uv's, setup-java's for Gradle or Maven, and setup-go's pointed at the module's `go.sum`.
- `sdlc-contract.yml` runs when the contract, its check script or its own workflow changes, and downloads oasdiff's
  release binary, checked against the release's checksums. *Amended 2026-12-11:* it runs on every pull request
  again, as SET-FR-019 requires of a check a repo makes required; its first step passes a pull request that leaves
  those files alone, before oasdiff is fetched.

## Consequences

- About 70% fewer billed minutes on the measured repos (1,030 to about 300 a month).
- A direct push to `main` isn't checked, and the merged result isn't verified again: a PR merged while `main` moved
  under it is tested only as its branch was. Repos that need that set `ci.on_push`.
- A required status check on a filtered workflow never reports for a skipped change and blocks the PR. GitHub's free
  plan has no branch protection for private repos; a repo that has it sets `ci.skip_paths: []`.
- A test that reads markdown (a docs check, a markdown fixture) doesn't run for a markdown-only change unless
  `ci.skip_paths` drops the glob.
