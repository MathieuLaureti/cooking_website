from fastapi import APIRouter, Depends, HTTPException, Query
from app.database import get_db
from app.auth import TokenUser, get_current_user
from sqlalchemy import select
from app.db_models.models import MatchChecker
from app.pydantic_models import match_checker
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/match_checker", tags=["Match Checker"])


@router.get("/ingredients", response_model=List[match_checker.MatchCheckerShort])
async def get_ingredient_list(
    vegetarian: bool = Query(
        False,
        description="When true, list vegetarian edition pairings; false = classic.",
    ),
    db: AsyncSession = Depends(get_db),
    _user: TokenUser = Depends(get_current_user),
):
    stmt = (
        select(MatchChecker.id, MatchChecker.title)
        .where(MatchChecker.vegetarian == vegetarian)
        .order_by(MatchChecker.title)
    )
    result = await db.execute(stmt)
    return result.mappings().all()


@router.get("/ingredient/{id}", response_model=match_checker.MatchCheckerFull)
async def get_ingredient_by_id(
    id: int,
    db: AsyncSession = Depends(get_db),
    _user: TokenUser = Depends(get_current_user),
):
    stmt = select(MatchChecker).where(MatchChecker.id == id)
    result = await db.execute(stmt)
    ingredient = result.scalar_one_or_none()

    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")

    return ingredient
