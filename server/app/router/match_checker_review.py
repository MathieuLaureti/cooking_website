from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import TokenUser, require_admin
from app.database import get_db
from app.db_models.models import MatchCheckerQaRun, MatchCheckerReview
from app.match_checker_qa_enqueue import accept_review_delete, reject_review
from app.match_checker_qa_worker import ACTIVE
from app.pydantic_models.match_checker_review import (
    MatchCheckerQaRunCreate,
    MatchCheckerQaRunItem,
    MatchCheckerReviewItem,
)

router = APIRouter(prefix="/match_checker_reviews", tags=["Match checker reviews"])


def _progress_label(row: MatchCheckerQaRun) -> str | None:
    if row.status not in ACTIVE and row.status != "completed":
        return None
    if row.pipeline_layer and row.layer_current is not None and row.layer_total is not None:
        return f"{row.pipeline_layer} - {row.layer_current}/{row.layer_total}"
    if row.status == "completed" and row.total_rows is not None:
        return f"Done — {row.queued_count} queued from {row.total_rows} rows"
    return None


def _run_item(row: MatchCheckerQaRun) -> MatchCheckerQaRunItem:
    return MatchCheckerQaRunItem(
        id=row.id,
        status=row.status,
        use_laya=row.use_laya,
        force_rescan=row.force_rescan,
        total_rows=row.total_rows,
        queued_count=row.queued_count,
        pipeline_layer=row.pipeline_layer,
        layer_current=row.layer_current,
        layer_total=row.layer_total,
        error=row.error,
        created_at=row.created_at,
        started_at=row.started_at,
        finished_at=row.finished_at,
        progress_label=_progress_label(row),
    )


async def _active_run_count(db: AsyncSession) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(MatchCheckerQaRun)
            .where(MatchCheckerQaRun.status.in_(ACTIVE))
        )
        or 0
    )


@router.get("", response_model=list[MatchCheckerReviewItem])
async def list_pending(
    db: AsyncSession = Depends(get_db),
    _admin: TokenUser = Depends(require_admin),
):
    rows = (
        await db.execute(
            select(MatchCheckerReview)
            .where(MatchCheckerReview.status == "pending")
            .order_by(MatchCheckerReview.id)
        )
    ).scalars().all()
    return [MatchCheckerReviewItem.model_validate(row) for row in rows]


@router.get("/runs", response_model=list[MatchCheckerQaRunItem])
async def list_runs(
    db: AsyncSession = Depends(get_db),
    _admin: TokenUser = Depends(require_admin),
):
    rows = (
        await db.execute(
            select(MatchCheckerQaRun).order_by(MatchCheckerQaRun.id.desc()).limit(10)
        )
    ).scalars().all()
    return [_run_item(row) for row in rows]


@router.post("/runs", response_model=MatchCheckerQaRunItem, status_code=status.HTTP_201_CREATED)
async def start_run(
    body: MatchCheckerQaRunCreate,
    db: AsyncSession = Depends(get_db),
    _admin: TokenUser = Depends(require_admin),
):
    if await _active_run_count(db) > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A match checker QA run is already queued or running",
        )
    row = MatchCheckerQaRun(
        status="queued",
        use_laya=body.use_laya,
        force_rescan=body.force_rescan,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _run_item(row)


@router.post("/{review_id}/accept", status_code=status.HTTP_204_NO_CONTENT)
async def accept_delete(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: TokenUser = Depends(require_admin),
):
    try:
        await accept_review_delete(db, review_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{review_id}/reject", response_model=MatchCheckerReviewItem)
async def reject_keep(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: TokenUser = Depends(require_admin),
):
    try:
        review = await reject_review(db, review_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return MatchCheckerReviewItem.model_validate(review)