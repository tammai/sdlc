# Re-vendor contracts 1.5.0 (a variable for form sign-in)

## Why

**Request (from the maintainer's session in rspec):** bring sdlc's copy of the shared contracts to 1.5.0, after product-rebuild released it (commit 314daeb).

1.5.0 names `ACCEPT_LOGIN_<NAME>` (`username:password`) for a UI test that must sign in through a form, and the bundle's secret scan no longer flags a key whose value is read from an `ACCEPT_` variable. A literal value, another variable or a bearer token is still an error.

## Decisions

| Decision | Ruled out | Why |
|---|---|---|
| Copy `contracts/v1/` byte-identical from product-rebuild 314daeb into `scripts/contracts/v1/` | Editing the copy | The contracts are vendored byte-identical and verified by `vendor-check` (spec 01, Distribution) |
| No code change outside the copy | Changes to sdlc's own scripts | Nothing outside the copy runs the bundle's secret scan |

## Acceptance criteria

- **AC-001** Given the vendored contracts, when `contracts.py vendor-check` runs, then it prints "matches MANIFEST (contracts 1.5.0)", and the vendored contract tests pass.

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
