"""Enqueue pending match_checker_review rows from a QA scan.

    docker compose exec server python scripts/flavor/vegetarian_qa_enqueue.py
    docker compose exec server python scripts/flavor/vegetarian_qa_enqueue.py --laya --force
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import AsyncSessionLocal, engine
from app.match_checker_qa import scan_rows
from app.match_checker_qa_enqueue import enqueue_findings, load_vegetarian_rows


async def _main(use_laya: bool, force: bool, offset: int, limit: int | None) -> int:
    async with AsyncSessionLocal() as session:
        rows = await load_vegetarian_rows(session)
    if offset:
        rows = rows[offset:]
    if limit is not None:
        rows = rows[:limit]

    findings = await scan_rows(rows, use_laya=use_laya)
    async with AsyncSessionLocal() as session:
        inserted = await enqueue_findings(session, findings, force_rescan=force)
    print(f"Scanned {len(rows)} rows; findings={len(findings)}; inserted_pending={inserted}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Enqueue vegetarian pairing QA reviews.")
    parser.add_argument("--laya", action="store_true")
    parser.add_argument("--force", action="store_true", help="Re-scan rows previously marked keep.")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    async def run() -> int:
        try:
            return await _main(args.laya, args.force, args.offset, args.limit)
        finally:
            await engine.dispose()

    raise SystemExit(asyncio.run(run()))


if __name__ == "__main__":
    main()