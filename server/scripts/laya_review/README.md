# Laya JSON review toolkit

Offline **classify → manual y/n → cleaned JSON** pipeline. Reused for vegetarian Flavor Bible extract now; CNF (or any JSON array) later via a new profile.

Uses the same Laya service as ingredient match: `POST http://192.168.2.99:11435/api/decide` via [`app.ingredient_match.decide`](../../app/ingredient_match.py) with **`focus=False`** (full JSON state must not run ingredient `focus_criteria`).

Profile fields: `auto_accept` (default `0.55`), `close_gap` (default `0.08`), `state_max_len`. Auto-accept uses the **probability of the chosen label**, not only API `confidence`.

## Files

| File | Role |
|------|------|
| `manifest.json` | Single state file: classify progress, flagged rows, review decisions |
| `profiles/*.json` | Profile id, few-shot path, default source/flagged/cleaned paths |
| `classify.py` | Script 1 — Laya every source row; append flagged to manifest |
| `review.py` | Script 2 — console y/n on flagged rows; write cleaned JSON |
| `build_clean.py` | Merge logic: auto-keep non-flagged + flagged with `keep` |

## Vegetarian bible workflow

```bash
# 1) Init manifest (once)
mkdir -p scripts/laya_review/runs/vegetarian
cp scripts/laya_review/examples/vegetarian_bible.manifest.json \
   scripts/laya_review/runs/vegetarian/manifest.json

# 2) Laya classify (~886 HTTP calls; resumable)
# After toolkit or profile changes, reset a bad partial run:
docker compose exec server python scripts/laya_review/classify.py \
  --manifest scripts/laya_review/runs/vegetarian/manifest.json \
  --reset-classify
docker compose exec server python scripts/laya_review/classify.py \
  --manifest scripts/laya_review/runs/vegetarian/manifest.json

# 3) Manual review (flagged only; y=keep, n=drop, q=save & exit)
docker compose exec -it server python scripts/laya_review/review.py \
  --manifest scripts/laya_review/runs/vegetarian/manifest.json

# 4) Replace source JSON and re-seed DB
cp scripts/laya_review/runs/vegetarian/data_vegetarian_bible_cleaned.json \
   scripts/flavor/data_vegetarian_bible.json
docker compose exec server env FORCE_MATCH_CHECKER_VEG_IMPORT=1 \
  python -m app.seed_match_checker_vegetarian
```

`runs/` is gitignored — keep manifests and cleaned files locally.

## Laya decisions

- **Auto-valid** (in final cleaned file, no manual step): Laya choice `valid` with label probability ≥ profile `auto_accept` (vegetarian bible: `0.55`) and a clear gap vs the second label.
- **Flagged**: any other choice, low probability, close probabilities, or HTTP error (retry by re-running classify — resumes at `classify.next_index`, or `--reset-classify` to start over).

## Add another dataset (e.g. CNF export)

1. Copy `profiles/vegetarian_bible.json` → `profiles/cnf_foods.json`.
2. Point `default_paths.source` at your export JSON array.
3. Add `profiles/cnf_foods_few_shot.json` with examples for that schema.
4. Same `classify.py` / `review.py` with `--profile profiles/cnf_foods.json`.

Manifest `version` is `1`; extend fields carefully for new profiles.