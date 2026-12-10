# Flavor JSON clean toolkit

Offline **rules scan → manual y/n → cleaned JSON** for the vegetarian Flavor Bible extract (and other JSON array profiles later).

No Laya / HTTP calls. **`see also`**, **`e.g.`**, and long index-style titles are **not** junk signals—only missing or blank pairing lists are flagged.

## Rules (candidates for y/n)

| `reason` | Meaning |
|----------|---------|
| `no_ingredient` | No `Ingredient` key (e.g. title-only split fragment) |
| `empty_ingredient` | `Ingredient: []` |
| `blank_pairs_only` | Every pairing name is empty / whitespace |

**Auto-kept:** at least one non-blank name in `Ingredient`. Expect **many** `no_ingredient` candidates from PDF split artifacts; after y/n you may drop only ~10–20 rows.

## Vegetarian bible workflow

```bash
mkdir -p scripts/flavor_json_clean/runs/vegetarian
cp scripts/flavor_json_clean/examples/vegetarian_bible.manifest.json \
   scripts/flavor_json_clean/runs/vegetarian/manifest.json

docker compose exec server python scripts/flavor_json_clean/scan.py \
  --manifest scripts/flavor_json_clean/runs/vegetarian/manifest.json

# Manual review: press y / n / q once (no Enter) when using -it
docker compose exec -it server python scripts/flavor_json_clean/review.py \
  --manifest scripts/flavor_json_clean/runs/vegetarian/manifest.json

cp scripts/flavor_json_clean/runs/vegetarian/data_vegetarian_bible_cleaned.json \
   scripts/flavor/data_vegetarian_bible.json
docker compose exec server env FORCE_MATCH_CHECKER_VEG_IMPORT=1 \
  python -m app.seed_match_checker_vegetarian
```

`--rescan` clears candidates and review decisions, then scans again.

`runs/` is gitignored — keep manifests and cleaned files locally.

## Files

| File | Role |
|------|------|
| `rules.py` | `has_real_pairing_list`, `junk_reason` |
| `scan.py` | Fill manifest `flagged_entries` |
| `review.py` | y/n on candidates; write cleaned JSON |
| `build_clean.py` | Drop flagged rows unless decision is `keep` |
| `manifest.json` | Scan stats + decisions (version 2) |