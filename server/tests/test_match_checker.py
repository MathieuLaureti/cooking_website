"""Match checker pairing API tests."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db_models.models import MatchChecker
from tests.conftest import bearer


@pytest.mark.integration
@pytest.mark.asyncio
async def test_list_ingredients_filters_edition(
    client: AsyncClient,
    db_session: AsyncSession,
    test_users: dict,
    make_token,
) -> None:
    db_session.add_all(
        [
            MatchChecker(
                title="Shared Title",
                avoid=[],
                affinities=[],
                matches=[["basil", 2]],
                vegetarian=False,
                attributes={},
            ),
            MatchChecker(
                title="Shared Title",
                avoid=[],
                affinities=["veg combo"],
                matches=[["tofu", 3]],
                vegetarian=True,
                attributes={"Flavor": "mild"},
            ),
            MatchChecker(
                title="Classic Only",
                avoid=[],
                affinities=[],
                matches=[],
                vegetarian=False,
                attributes={},
            ),
        ]
    )
    await db_session.commit()

    token = make_token(test_users["user"])
    classic = await client.get(
        "/match_checker/ingredients",
        params={"vegetarian": False},
        headers=bearer(token),
    )
    assert classic.status_code == 200
    classic_titles = {row["title"] for row in classic.json()}
    assert "Shared Title" in classic_titles
    assert "Classic Only" in classic_titles
    assert len(classic.json()) == 2

    veget = await client.get(
        "/match_checker/ingredients",
        params={"vegetarian": True},
        headers=bearer(token),
    )
    assert veget.status_code == 200
    assert len(veget.json()) == 1
    assert veget.json()[0]["title"] == "Shared Title"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_get_ingredient_includes_attributes(
    client: AsyncClient,
    db_session: AsyncSession,
    test_users: dict,
    make_token,
) -> None:
    row = MatchChecker(
        title="Achiote",
        avoid=["bitter"],
        affinities=["achiote + citrus"],
        matches=[["citrus", 2]],
        vegetarian=True,
        attributes={"Flavor": "earthy", "Volume": "medium"},
    )
    db_session.add(row)
    await db_session.commit()
    await db_session.refresh(row)

    token = make_token(test_users["user"])
    response = await client.get(
        f"/match_checker/ingredient/{row.id}",
        headers=bearer(token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["vegetarian"] is True
    assert body["attributes"]["Flavor"] == "earthy"
    assert body["matches"] == [["citrus", 2]]