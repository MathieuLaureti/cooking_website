"""Import vegetarian Flavor Bible JSON into match_checker (vegetarian=True).

Run from the server container:

    docker compose exec server python -m app.seed_match_checker_vegetarian

Skips if any row already has vegetarian=True unless FORCE_MATCH_CHECKER_VEG_IMPORT=1.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from sqlalchemy import delete, func, select

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import AsyncSessionLocal
from app.db_models.models import MatchChecker

JSON_PATH = ROOT / "scripts" / "flavor" / "data_vegetarian_bible.json"

RESERVED = frozenset({"title", "Ingredient", "Avoid", "Afinities"})


def _loads_list(raw) -> list:
    if raw is None:
        return []
    return raw if isinstance(raw, list) else []


def load_rows() -> list[MatchChecker]:
    if not JSON_PATH.exists():
        raise FileNotFoundError(f"Vegetarian JSON not found at {JSON_PATH}")

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Expected a JSON array of ingredients")

    items: list[MatchChecker] = []
    for entry in data:
        if not isinstance(entry, dict) or not entry.get("title"):
            continue
        attributes = {
            k: str(v)
            for k, v in entry.items()
            if k not in RESERVED and isinstance(v, str)
        }
        items.append(
            MatchChecker(
                title=entry["title"],
                avoid=_loads_list(entry.get("Avoid")),
                affinities=_loads_list(entry.get("Afinities")),
                matches=entry.get("Ingredient") or [],
                vegetarian=True,
                attributes=attributes,
            )
        )
    return items


async def seed() -> None:
    force = os.environ.get("FORCE_MATCH_CHECKER_VEG_IMPORT") == "1"
    items = load_rows()
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(
            select(func.count())
            .select_from(MatchChecker)
            .where(MatchChecker.vegetarian.is_(True))
        )
        if existing and not force:
            print(f"match_checker already has {existing} vegetarian rows; skipping.")
            return
        if existing and force:
            await db.execute(delete(MatchChecker).where(MatchChecker.vegetarian.is_(True)))
        db.add_all(items)
        await db.commit()
        print(f"Imported {len(items)} vegetarian match_checker rows.")


if __name__ == "__main__":
    asyncio.run(seed())