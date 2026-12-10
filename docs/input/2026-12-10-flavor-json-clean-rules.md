# Replace Laya JSON review with rules-based junk scan

**Status:** ready-for-github  
**Change type:** feature

## Problem

Laya `classify` on vegetarian bible flags ~90% of rows; goal is only obvious junk (no real `Ingredient` pairing list), manual y/n on a small candidate set.

## Solution

New `server/scripts/flavor_json_clean/`: `rules.py` + `scan.py` + manifest v2 + existing y/n review + `build_clean.py`. Remove `laya_review` Laya stack. Revert `ingredient_match.decide()` kwargs from #44.

## Acceptance

- Scan flags only `no_ingredient` / `empty_ingredient` / `blank_pairs_only`
- Docs and tests updated; #43 closed; PR #44 superseded