"""Print vegetarian match_checker rows flagged by QA rules and optional Laya.

No database writes.

    docker compose exec server python scripts/flavor/vegetarian_qa_preview.py
    docker compose exec server python scripts/flavor/vegetarian_qa_preview.py --laya --limit 20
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
from app.match_checker_qa_enqueue import load_vegetarian_rows


def _print_rows(rows) -> None:
    for finding in rows:
        reasons = ",".join(finding.rule_reasons) if finding.rule_reasons else ""
        conf = "" if finding.confidence is None else f"{finding.confidence:.3f}"
        print(
            f"{finding.row.id}\t{finding.source_layer}\t{finding.suggested_action}\t{conf}\t{reasons}\t{finding.row.title[:120]}"
        )


async def _main(use_laya: bool, offset: int, limit: int | None) -> int:
    async with AsyncSessionLocal() as session:
        all_rows = await load_vegetarian_rows(session)
    if offset:
        all_rows = all_rows[offset:]
    if limit is not None:
        all_rows = all_rows[:limit]

    findings = await scan_rows(all_rows, use_laya=use_laya)
    print("id\tlayer\taction\tconfidence\trule_reasons\ttitle")
    _print_rows(findings)
    print(
        f"\n# scanned={len(all_rows)} flagged={len(findings)} laya={'on' if use_laya else 'off'}",
        file=sys.stderr,
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview vegetarian pairing QA findings.")
    parser.add_argument("--laya", action="store_true", help="Run Laya on survivors after rules.")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    async def run() -> int:
        try:
            return await _main(args.laya, args.offset, args.limit)
        finally:
            await engine.dispose()

    raise SystemExit(asyncio.run(run()))


if __name__ == "__main__":
    main()