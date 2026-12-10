# Match checker

## What it does

Lets you search a seeded catalog of ingredients and see pairing **affinities**, things to **avoid**, and **match scores** (1–4) against other ingredients. The same panel toggles to **Nutrition**, which searches the Canadian Nutrient File and shows amounts per 100 g. Requires login (any role).

## User flow

```mermaid
flowchart TD
  signIn[Sign in] --> panel[Matcher panel]
  panel --> pairings[Pairings]
  panel --> nutrition[Nutrition]
  pairings --> pairList[Client filter of the pairing list]
  pairList --> pairDetail[Affinities, avoid, scores]
  nutrition --> window[First 50 foods]
  window --> type[Type a query]
  type --> replace[Replace the window with the first 50 matches]
  window --> scrollDown[Scroll down]
  scrollDown --> nextWindow[Next 50, drop the previous window]
  window --> scrollUp[Scroll up]
  scrollUp --> prevWindow[Previous 50, drop the later window]
  window --> food[Click a food]
  food --> facts[Per 100 g facts]
```

1. Sign in (see [auth](auth.md)).
2. Page load fetches the classic pairing list (`GET .../ingredients?vegetarian=false`). Opening Nutrition fetches the first 50 foods.
3. The panel header toggles **Pairings** and **Nutrition**. Switching clears the search and the open record.
4. In **Pairings**, a **Classic / Vege** toggle (left of the search field) reloads the list with `vegetarian=false` or `true`. Duplicate titles across editions are separate rows (different ids).
5. Clicking the search field or typing focuses this panel (`isActive`) and opens the picker list; focusing again while a pairing or food detail is open clears the detail but keeps the search text so you can pick again. Pairings filter client-side (`includes`, case-insensitive) on `title`. When a pairing or food detail is open, the search panel shrinks to the header + input and the recipe panel expands; the detail pane uses the remaining height.
6. Clicking a pairing row loads detail: left column — vegetarian `attributes` (Flavor, Volume, Tip, substitutes, etc.), affinities, and avoid (independent scroll); right column — scored matches (independent scroll). Clicking a food row loads nutrition facts: energy, protein, fat, saturated fat, carbohydrate, sugars, fibre, and sodium first, then the remaining nutrients.

Only one of match-checker / recipes is “active” at a time (`console/src/App.tsx`).

## UI

- `console/src/components/MatchChecker.tsx` — Pairings / Nutrition toggle, search, list, detail.
- API calls via `console/src/api/client.ts` with Bearer token. Pairings use `${API_PREFIX}/match_checker`. Nutrition uses `${API_PREFIX}/nutrition`.
- Score colors: 4 orange, 3 gold, 2 light, else muted.
- Nutrition detail is labeled **Per 100 g**. The highlighted rows use CNF codes 208, 203, 204, 606, 205, 269, 291, and 307.

## Backend

- Router: `server/app/router/match_checker.py` — two GET routes, no writes. Nutrition: `server/app/router/nutrition.py` — list and one food, no writes.
- Auth: `Depends(get_current_user)` on both routers.
- Models: `MatchChecker` and `CatalogFood` / `CatalogNutrient` / `CatalogFoodNutrient` in `server/app/db_models/models.py`.
- No Redis, no model calls.

## Data

Table `match_checker`. Classic rows (`vegetarian=false`) seed from legacy SQLite `api_ingredient` via `python -m app.sqlitetopostgres` when the table has no rows. Vegetarian rows (`vegetarian=true`) import from `server/scripts/flavor/data_vegetarian_bible.json` via `python -m app.seed_match_checker_vegetarian` when no vegetarian rows exist (or when `FORCE_MATCH_CHECKER_VEG_IMPORT=1`). Both run from `server/wait-for-db.sh` on container start. Nutrition reads `catalog_food` and `catalog_food_nutrient`, seeded from `server/seed/cnf/` via `python -m app.seed_cnf` when no `source = cnf` food exists. Dev uses DB `cooking_dev`; prod uses `cooking_main` — seed each database separately. See [data model](../data-model.md) and [operations](../operations.md#schema-and-seed).

## Edge cases

- Empty `avoid` / `affinities` / `matches` are valid (many seed rows).
- Unknown pairing `id` → 404; the UI does not surface that as a message.
- Unknown nutrition `food_id` → 404.
- Nutrition keeps only the current 50-food window. `has_more` false means there is no next window. `offset` 0 means there is no previous window. A query that matches nothing shows "No foods match". An empty catalog (seed has not run) shows the same empty state.
- No user-facing create/update/delete API. Clean vegetarian extract offline with [`server/scripts/flavor_json_clean/`](../server/scripts/flavor_json_clean/README.md), then re-seed (`docs/operations.md`).
- Unauthenticated request → 401.
