"""Match checker vegetarian QA tests."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select

from app.db_models.models import MatchChecker, MatchCheckerReview
from app.match_checker_qa import PairingRow, apply_rules, classify_row_rules_only
from app.match_checker_qa_enqueue import enqueue_findings, pairing_row_from_model
from tests.conftest import bearer


def test_apply_rules_cross_reference():
    row = PairingRow(
        id=1,
        title="CREAM CHEESE (see CHEESE, CREAM)",
        avoid=[],
        affinities=[],
        matches=[(" ", 1)],
        attributes={},
        vegetarian=True,
    )
    reasons = apply_rules(row)
    assert "title_cross_reference" in reasons
    finding = classify_row_rules_only(row)
    assert finding is not None
    assert finding.suggested_action == "rule_only"


def test_apply_rules_narrative_pairing():
    row = PairingRow(
        id=2,
        title="TEST",
        avoid=[],
        affinities=[],
        matches=[("we make our own cream cheese on our bagel every morning", 1)],
        attributes={},
        vegetarian=True,
    )
    reasons = apply_rules(row)
    assert "pairing_narrative_prose" in reasons or "pairing_long_name" in reasons


@pytest.mark.integration
@pytest.mark.asyncio
async def test_enqueue_from_rules(
    db_session: AsyncSession,
) -> None:
    row = MatchChecker(
        title="STUB (see OTHER)",
        avoid=[],
        affinities=[],
        matches=[[" ", 1]],
        vegetarian=True,
        attributes={},
    )
    db_session.add(row)
    await db_session.commit()
    await db_session.refresh(row)

    pairing = pairing_row_from_model(row)
    finding = classify_row_rules_only(pairing)
    assert finding is not None
    inserted = await enqueue_findings(db_session, [finding], force_rescan=False)
    assert inserted == 1
    pending = await db_session.scalar(
        select(MatchCheckerReview).where(MatchCheckerReview.status == "pending")
    )
    assert pending is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_accept_deletes_row(
    client: AsyncClient,
    db_session: AsyncSession,
    test_users: dict,
    make_token,
) -> None:
    row = MatchChecker(
        title="DELETE ME",
        avoid=[],
        affinities=[],
        matches=[["basil", 2]],
        vegetarian=True,
        attributes={},
    )
    db_session.add(row)
    await db_session.commit()
    await db_session.refresh(row)
    review = MatchCheckerReview(
        match_checker_id=row.id,
        title=row.title,
        snippet={"matches_preview": [["basil", 2]]},
        suggested_action="rule_only",
        source_layer="rules",
        status="pending",
    )
    db_session.add(review)
    await db_session.commit()
    await db_session.refresh(review)

    token = make_token(test_users["admin"])
    response = await client.post(
        f"/match_checker_reviews/{review.id}/accept",
        headers=bearer(token),
    )
    assert response.status_code == 204

    missing = await client.get(
        f"/match_checker/ingredient/{row.id}",
        headers=bearer(token),
    )
    assert missing.status_code == 404


@pytest.mark.integration
@pytest.mark.asyncio
async def test_reject_keeps_row(
    client: AsyncClient,
    db_session: AsyncSession,
    test_users: dict,
    make_token,
) -> None:
    row = MatchChecker(
        title="KEEP ME",
        avoid=[],
        affinities=[],
        matches=[],
        vegetarian=True,
        attributes={},
    )
    db_session.add(row)
    await db_session.commit()
    await db_session.refresh(row)
    review = MatchCheckerReview(
        match_checker_id=row.id,
        title=row.title,
        snippet={},
        suggested_action="unclear",
        source_layer="laya",
        status="pending",
    )
    db_session.add(review)
    await db_session.commit()
    await db_session.refresh(review)

    token = make_token(test_users["admin"])
    response = await client.post(
        f"/match_checker_reviews/{review.id}/reject",
        headers=bearer(token),
    )
    assert response.status_code == 200
    still = await db_session.get(MatchChecker, row.id)
    assert still is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_list_reviews_forbidden_for_user(
    client: AsyncClient,
    test_users: dict,
    make_token,
) -> None:
    token = make_token(test_users["user"])
    response = await client.get("/match_checker_reviews", headers=bearer(token))
    assert response.status_code == 403