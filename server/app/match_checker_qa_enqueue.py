"""Insert pending match_checker_review rows from QA findings."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models.models import MatchChecker, MatchCheckerReview
from app.match_checker_qa import PairingRow, QaFinding, scan_rows


def pairing_row_from_model(row: MatchChecker) -> PairingRow:
    matches = [(str(name), int(score)) for name, score in (row.matches or [])]
    attrs = {str(k): str(v) for k, v in (row.attributes or {}).items()}
    return PairingRow(
        id=row.id,
        title=row.title,
        avoid=list(row.avoid or []),
        affinities=list(row.affinities or []),
        matches=matches,
        attributes=attrs,
        vegetarian=bool(row.vegetarian),
    )


async def load_vegetarian_rows(session: AsyncSession) -> list[PairingRow]:
    rows = (
        await session.execute(
            select(MatchChecker).where(MatchChecker.vegetarian.is_(True)).order_by(MatchChecker.id)
        )
    ).scalars().all()
    return [pairing_row_from_model(row) for row in rows]


async def existing_review_ids(
    session: AsyncSession,
    *,
    force_rescan: bool,
) -> set[int]:
    stmt = select(MatchCheckerReview.match_checker_id, MatchCheckerReview.status)
    pairs = (await session.execute(stmt)).all()
    blocked: set[int] = set()
    for match_checker_id, status in pairs:
        if status == "pending":
            blocked.add(match_checker_id)
        elif status == "resolved_keep" and not force_rescan:
            blocked.add(match_checker_id)
    return blocked


async def enqueue_findings(
    session: AsyncSession,
    findings: list[QaFinding],
    *,
    force_rescan: bool,
) -> int:
    blocked = await existing_review_ids(session, force_rescan=force_rescan)
    inserted = 0
    for finding in findings:
        row_id = finding.row.id
        if row_id in blocked:
            continue
        session.add(
            MatchCheckerReview(
                match_checker_id=row_id,
                title=finding.row.title,
                snippet=finding.snippet(),
                suggested_action=finding.suggested_action,
                source_layer=finding.source_layer,
                confidence=finding.confidence,
                probabilities=finding.probabilities,
                status="pending",
            )
        )
        blocked.add(row_id)
        inserted += 1
    await session.commit()
    return inserted


async def accept_review_delete(session: AsyncSession, review_id: int) -> None:
    review = await session.get(MatchCheckerReview, review_id)
    if review is None or review.status != "pending":
        raise LookupError("Review not found or not pending")
    row = await session.get(MatchChecker, review.match_checker_id)
    if row is None:
        review.status = "resolved_deleted"
        review.resolved_at = datetime.now(timezone.utc)
        await session.commit()
        return
    if not row.vegetarian:
        raise ValueError("Only vegetarian pairing rows can be deleted through this queue")
    await session.delete(row)
    await session.commit()


async def reject_review(session: AsyncSession, review_id: int) -> MatchCheckerReview:
    review = await session.get(MatchCheckerReview, review_id)
    if review is None or review.status != "pending":
        raise LookupError("Review not found or not pending")
    review.status = "resolved_keep"
    review.resolved_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(review)
    return review