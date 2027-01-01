from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_session
from app.modules.analytics import service
from app.modules.analytics.schemas import (
    ActivityTimelineResponse,
    AnalyticsOverviewResponse,
    AnalyticsPeriod,
    CoupleAnalyticsResponse,
    GameAnalyticsResponse,
)
from app.modules.users.models import User

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def get_analytics_overview(
    period: AnalyticsPeriod | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> AnalyticsOverviewResponse:
    return await service.get_overview(session, user, period, start_date, end_date)


@router.get("/couple", response_model=CoupleAnalyticsResponse)
async def get_analytics_couple(
    period: AnalyticsPeriod | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> CoupleAnalyticsResponse:
    return await service.get_couple_analytics(session, user, period, start_date, end_date)


@router.get("/games", response_model=GameAnalyticsResponse)
async def get_analytics_games(
    period: AnalyticsPeriod | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> GameAnalyticsResponse:
    return await service.get_game_analytics(session, user, period, start_date, end_date)


@router.get("/activity", response_model=ActivityTimelineResponse)
async def get_analytics_activity(
    period: AnalyticsPeriod | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ActivityTimelineResponse:
    return await service.get_activity_timeline(
        session, user, period, start_date, end_date, page, page_size
    )
