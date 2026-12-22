# Re-vendor contracts 1.4.0 (example addresses in an acceptance bundle)

## Why

**Request (from the maintainer's session in rspec):** bring sdlc's copy of the shared contracts to 1.4.0, after product-rebuild released it (commit 98aae30, branch `2026-12-22-s-contracts-1-4-0`).

sdlc's copy was at 1.3.0, so this takes two releases in one step:
- 1.3.1: `check_departures` accepts the rule `equiv-trace:<name>`.
- 1.4.0: `check_bundle` allows a URL whose host is exactly `example.com`, `example.org` or `example.net` (example data); every other `scheme://` is still an error. rspec's verify on a bookmark manager could not produce a valid bundle without it.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| Copy `contracts/v1/` byte-identical from product-rebuild 98aae30 into `scripts/contracts/v1/` | Editing the copy | The contracts are vendored byte-identical and verified by `vendor-check` (spec 01, Distribution) |
| No code change outside the copy | Changes to sdlc's own scripts | Nothing outside the copy calls `check_departures` or `check_bundle`'s URL scan |

## Acceptance criteria

- **AC-001** Given the vendored contracts, when `contracts.py vendor-check` runs, then it prints "matches MANIFEST (contracts 1.4.0)", and the vendored contract tests pass.

## Acceptance tests

| AC | Test | Run |
|---|---|---|
| AC-001 | tests/test_contracts_vendor.py | `python3 -m unittest discover -s tests -t tests -k test_contracts_vendor` |

## Must never break

- `scripts/contracts/v1/` stays byte-identical to product-rebuild's copy, and every other test passes unchanged.

## Out of scope

- A release of sdlc.

## Review

No review ran. This change was made by hand from a session in the rspec repository, not through `/sdlc:start`, so it has no state file.
