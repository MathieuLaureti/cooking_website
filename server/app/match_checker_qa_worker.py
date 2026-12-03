"""Background worker for vegetarian match_checker QA scans."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.database import AsyncSessionLocal
from app.db_models.models import MatchCheckerQaRun
from app.match_checker_qa import scan_rows
from app.match_checker_qa_enqueue import enqueue_findings, load_vegetarian_rows

logger = logging.getLogger(__name__)

ACTIVE = ("queued", "running")


async def reset_running() -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(MatchCheckerQaRun)
            .where(MatchCheckerQaRun.status == "running")
            .values(status="queued")
        )
        await session.commit()


async def claim_next() -> int | None:
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(MatchCheckerQaRun)
                .where(MatchCheckerQaRun.status == "queued")
                .order_by(MatchCheckerQaRun.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        row.status = "running"
        row.started_at = datetime.now(timezone.utc)
        await session.commit()
        return row.id


async def _set_progress(
    run_id: int,
    *,
    pipeline_layer: str,
    layer_current: int,
    layer_total: int,
    queued_count: int,
    total_rows: int | None = None,
) -> None:
    async with AsyncSessionLocal() as session:
        row = await session.get(MatchCheckerQaRun, run_id)
        if row is None or row.status != "running":
            return
        row.pipeline_layer = pipeline_layer
        row.layer_current = layer_current
        row.layer_total = layer_total
        row.queued_count = queued_count
        if total_rows is not None:
            row.total_rows = total_rows
        await session.commit()


async def _finish(run_id: int, *, status: str, queued_count: int, error: str | None) -> None:
    async with AsyncSessionLocal() as session:
        row = await session.get(MatchCheckerQaRun, run_id)
        if row is None:
            return
        row.status = status
        row.queued_count = queued_count
        row.error = error
        row.finished_at = datetime.now(timezone.utc)
        row.pipeline_layer = None
        await session.commit()


async def process_run(run_id: int) -> None:
    async with AsyncSessionLocal() as session:
        run = await session.get(MatchCheckerQaRun, run_id)
        if run is None or run.status != "running":
            return
        use_laya = run.use_laya
        force_rescan = run.force_rescan

    async with AsyncSessionLocal() as session:
        rows = await load_vegetarian_rows(session)

    if not rows:
        await _finish(run_id, status="failed", queued_count=0, error="No vegetarian match_checker rows")
        return

    await _set_progress(
        run_id,
        pipeline_layer="Scan",
        layer_current=0,
        layer_total=len(rows),
        queued_count=0,
        total_rows=len(rows),
    )

    last_flush = 0.0
    finding_count = 0

    async def on_progress(layer: str, current: int, total: int, findings: int) -> None:
        nonlocal last_flush, finding_count
        finding_count = findings
        now = time.monotonic()
        if use_laya and current not in (total,) and now - last_flush < 2.0:
            return
        last_flush = now
        await _set_progress(
            run_id,
            pipeline_layer=layer,
            layer_current=current,
            layer_total=total,
            queued_count=findings,
        )

    try:
        findings = await scan_rows(rows, use_laya=use_laya, on_progress=on_progress)
    except Exception as exc:
        logger.exception("Match checker QA run %s failed", run_id)
        await _finish(run_id, status="failed", queued_count=finding_count, error=str(exc)[:4000])
        return

    try:
        async with AsyncSessionLocal() as session:
            inserted = await enqueue_findings(session, findings, force_rescan=force_rescan)
    except Exception as exc:
        logger.exception("Match checker QA enqueue failed for run %s", run_id)
        await _finish(run_id, status="failed", queued_count=finding_count, error=str(exc)[:4000])
        return

    await _finish(run_id, status="completed", queued_count=inserted, error=None)


async def match_checker_qa_worker() -> None:
    while True:
        try:
            await reset_running()
            break
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Match checker QA worker could not reset running rows")
            await asyncio.sleep(2)
    while True:
        try:
            run_id = await claim_next()
            if run_id is None:
                await asyncio.sleep(1)
                continue
            await process_run(run_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Match checker QA worker loop")
            await asyncio.sleep(1)