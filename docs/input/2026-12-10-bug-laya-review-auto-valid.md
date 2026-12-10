# Laya review classify never auto-valid

**Status:** ready-for-github  
**Change type:** bugfix

## Actual

Running `laya_review/classify.py` on vegetarian bible (~886 rows) yields `auto_valid=0` and every row flagged.

## Expected

Rows Laya labels `valid` with sufficient probability should auto-pass without manual y/n.

## Root cause

1. `ingredient_match.decide()` runs `focus_criteria()` on full JSON `state`, which often removes `valid` from the choice set.
2. Auto-accept uses API `confidence` only (often much lower than `probabilities.valid`); threshold 0.75 is too strict for this task.

## Scope

- `decide()` optional flags for JSON classification (no focus, no reject-on-close).
- `laya_client` uses those flags + profile `auto_accept` / `close_gap` with probability-aware uncertain check.
- `--reset-classify` on classify script; doc note to reset partial bad runs.