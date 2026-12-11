---
type: gotcha
title: A pending relaxation is measured against what was accepted, not the default
description: A setting that loosens a check holds its accepted value until the user replies, even below the default.
tags: [hooks, trust-anchor, config]
updated: 2026-12-11
---

# A pending relaxation is measured against what was accepted, not the default

## Symptom
With `review_budget` 60 s accepted and 300 s written into config but not yet accepted, Review ran commands for
120 s: the change loosened the budget before the user replied (3.29.0 smoke of #199).

## Cause
`review_budget()` capped a pending value at `max(accepted, default)`, and the trust anchor only reported a budget
longer than the default. Anything between the accepted value and the default slipped through both, without a notice.

## Fix
Compare to the accepted value on both sides: the effective setting is `min(configured, accepted)` and the trust anchor
reports any value looser than the accepted one (`hooks/sdlc_scopes.py`, `hooks/trust_anchor.py`). A setting with a
choice rather than a number (`models` top `session`) is the same: the accepted choice holds until the reply.

## How to detect early
A test that accepts a value stricter than the default, writes a looser one without accepting it, and checks that the
accepted value still holds (`tests/test_prove_budget.py`, `tests/test_modes.py`).
