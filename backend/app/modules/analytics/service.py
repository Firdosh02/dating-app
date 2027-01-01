import logging
import math
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics import repository
from app.modules.analytics.models import AnalyticsEventType, InteractionEvent
from app.modules.analytics.schemas import (
    ActivityItem,
    ActivityTimelineResponse,
    AnalyticsOverviewResponse,
    AnalyticsPeriod,
    CategoryCount,
    CoupleAnalyticsResponse,
    DateRangeMeta,
    EngagementTrendPoint,
    GameAnalyticsResponse,
    GameCategoryBreakdown,
    GameParticipationStats,
)
from app.modules.couples.models import Couple, CoupleMember
from app.modules.users.models import User

logger = logging.getLogger(__name__)

_FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "answer",
        "answer_text",
        "answer_value",
        "value",
        "password",
        "password_hash",
        "token",
        "access_token",
        "email",
    }
)


def sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    cleaned: dict[str, Any] = {}
    for key, val in metadata.items():
        if key.lower() in _FORBIDDEN_METADATA_KEYS:
            continue
        if isinstance(val, dict):
            cleaned[key] = sanitize_metadata(val)
        else:
            cleaned[key] = val
    return cleaned


def build_event(
    *,
    event_type: AnalyticsEventType | str,
    couple_id: UUID | None = None,
    user_id: UUID | None = None,
    game_id: UUID | None = None,
    session_id: UUID | None = None,
    metadata: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> InteractionEvent:
    return InteractionEvent(
        couple_id=couple_id,
        user_id=user_id,
        game_id=game_id,
        session_id=session_id,
        event_type=str(event_type),
        idempotency_key=idempotency_key,
        metadata_json=sanitize_metadata(metadata),
    )


async def stage_event(
    session: AsyncSession,
    *,
    event_type: AnalyticsEventType | str,
    couple_id: UUID | None = None,
    user_id: UUID | None = None,
    game_id: UUID | None = None,
    session_id: UUID | None = None,
    metadata: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> bool:
    """Add an event to the current transaction if idempotency_key is not already present.

    Note: Caller is responsible for committing. Returns False if duplicate detected.
    """
    try:
        if idempotency_key is not None:
            with session.no_autoflush:
                exists = await session.scalar(
                    select(InteractionEvent.id).where(
                        InteractionEvent.idempotency_key == idempotency_key
                    )
                )
            if exists is not None:
                return False
        session.add(
            build_event(
                event_type=event_type,
                couple_id=couple_id,
                user_id=user_id,
                game_id=game_id,
                session_id=session_id,
                metadata=metadata,
                idempotency_key=idempotency_key,
            )
        )
        return True
    except Exception:
        logger.exception("Failed to stage analytics event %s", event_type)
        return False


async def record_event(
    session: AsyncSession,
    *,
    event_type: AnalyticsEventType | str,
    couple_id: UUID | None = None,
    user_id: UUID | None = None,
    game_id: UUID | None = None,
    session_id: UUID | None = None,
    metadata: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> InteractionEvent | None:
    """Safely record and commit an analytics event without corrupting gameplay state.

    Uses a dedicated rollback on failure so callers stay isolated from analytics errors.
    """
    if idempotency_key is not None:
        try:
            existing = await session.scalar(
                select(InteractionEvent).where(
                    InteractionEvent.idempotency_key == idempotency_key
                )
            )
            if existing is not None:
                return existing
        except Exception:
            logger.exception("Failed to check duplicate analytics event %s", idempotency_key)
            return None

    event = build_event(
        event_type=event_type,
        couple_id=couple_id,
        user_id=user_id,
        game_id=game_id,
        session_id=session_id,
        metadata=metadata,
        idempotency_key=idempotency_key,
    )
    session.add(event)
    try:
        await session.commit()
        return event
    except IntegrityError:
        await session.rollback()
        if idempotency_key is not None:
            return await session.scalar(
                select(InteractionEvent).where(
                    InteractionEvent.idempotency_key == idempotency_key
                )
            )
        logger.warning("Integrity error while recording analytics event %s", event_type)
        return None
    except Exception:
        await session.rollback()
        logger.exception("Failed to record analytics event %s", event_type)
        return None


async def get_user_active_couple_id(session: AsyncSession, user_id: UUID) -> UUID | None:
    return await session.scalar(
        select(CoupleMember.couple_id).where(
            CoupleMember.user_id == user_id, CoupleMember.is_active.is_(True)
        )
    )


async def require_active_couple(session: AsyncSession, user: User) -> Couple:
    couple = await repository.get_active_couple_for_user(session, user.id)
    if couple is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active couple membership required to view analytics",
        )
    return couple


def resolve_date_range(
    period: AnalyticsPeriod | None,
    start_date: date | None,
    end_date: date | None,
) -> tuple[DateRangeMeta, datetime | None, datetime | None]:
    has_explicit_dates = start_date is not None or end_date is not None
    if has_explicit_dates and period is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either period or start_date/end_date, not both",
        )
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must be on or before end_date",
        )

    if has_explicit_dates:
        start_dt = datetime.combine(start_date, time.min, tzinfo=UTC) if start_date else None
        end_dt = datetime.combine(end_date, time.max, tzinfo=UTC) if end_date else None
        return DateRangeMeta(period=None, start_date=start_dt, end_date=end_dt), start_dt, end_dt

    effective_period: AnalyticsPeriod = period or "30d"
    now = datetime.now(UTC)
    if effective_period == "all":
        return DateRangeMeta(period="all", start_date=None, end_date=None), None, None

    days_map = {"7d": 7, "30d": 30, "90d": 90}
    start_dt = now - timedelta(days=days_map[effective_period])
    return (
        DateRangeMeta(period=effective_period, start_date=start_dt, end_date=now),
        start_dt,
        now,
    )


def _format_activity_description(event: InteractionEvent, game_title: str | None, user_name: str | None) -> str:
    actor = user_name or "A partner"
    title_suffix = f' "{game_title}"' if game_title else ""
    meta = event.metadata_json or {}
    match event.event_type:
        case AnalyticsEventType.USER_REGISTERED:
            return f"{actor} joined TogetherAI"
        case AnalyticsEventType.COUPLE_CREATED:
            return f"{actor} created your couple space"
        case AnalyticsEventType.PARTNER_JOINED:
            return f"{actor} joined your couple space"
        case AnalyticsEventType.INTERESTS_UPDATED:
            return f"{actor} updated their interests"
        case AnalyticsEventType.GAME_GENERATED:
            return f"New game generated{title_suffix}"
        case AnalyticsEventType.GAME_STARTED:
            return f"Started playing{title_suffix}"
        case AnalyticsEventType.GAME_COMPLETED:
            return f"Completed{title_suffix} together"
        case AnalyticsEventType.GAME_ABANDONED:
            return f"Session ended early for{title_suffix}"
        case AnalyticsEventType.QUESTION_ANSWERED:
            pos = meta.get("question_position")
            if pos is not None:
                return f"{actor} answered question {pos}{title_suffix}"
            return f"{actor} answered a question{title_suffix}"
        case AnalyticsEventType.SESSION_DURATION:
            secs = meta.get("duration_seconds")
            if isinstance(secs, (int, float)):
                mins = max(1, round(secs / 60))
                return f"Played{title_suffix} for about {mins} min"
            return f"Session duration recorded for{title_suffix}"
        case AnalyticsEventType.PARTNER_DISCONNECTED:
            return f"{actor} disconnected from{title_suffix or ' the session'}"
        case _:
            return event.event_type.replace("_", " ").capitalize()


def _to_activity_items(rows) -> list[ActivityItem]:
    items: list[ActivityItem] = []
    for event, game, user in rows:
        game_title = game.title if game else None
        game_category = game.category if game else None
        partner_name = user.display_name if user else None
        items.append(
            ActivityItem(
                id=event.id,
                event_type=event.event_type,
                created_at=event.created_at,
                game_id=event.game_id,
                game_title=game_title,
                game_category=game_category,
                session_id=event.session_id,
                description=_format_activity_description(event, game_title, partner_name),
                partner_name=partner_name,
                user_id=event.user_id,
            )
        )
    return items


async def get_overview(
    session: AsyncSession,
    user: User,
    period: AnalyticsPeriod | None,
    start_date: date | None,
    end_date: date | None,
) -> AnalyticsOverviewResponse:
    couple = await require_active_couple(session, user)
    date_range, start_dt, end_dt = resolve_date_range(period, start_date, end_date)
    counts = await repository.get_overview_counts(session, couple.id, start_dt, end_dt)
    return AnalyticsOverviewResponse(couple_id=couple.id, date_range=date_range, **counts)


async def get_couple_analytics(
    session: AsyncSession,
    user: User,
    period: AnalyticsPeriod | None,
    start_date: date | None,
    end_date: date | None,
) -> CoupleAnalyticsResponse:
    couple = await require_active_couple(session, user)
    date_range, start_dt, end_dt = resolve_date_range(period, start_date, end_date)
    overview = await repository.get_overview_counts(session, couple.id, start_dt, end_dt)
    categories = await repository.get_category_breakdown(session, couple.id, start_dt, end_dt)
    trends = await repository.get_engagement_trends(session, couple.id, start_dt, end_dt)
    activity_rows, _ = await repository.get_activity_page(
        session, couple.id, start_dt, end_dt, page=1, page_size=10
    )

    return CoupleAnalyticsResponse(
        couple_id=couple.id,
        couple_name=couple.name,
        date_range=date_range,
        total_games_played_together=overview["total_games_completed"],
        total_questions_answered_together=overview["total_questions_answered"],
        most_played_categories=[
            CategoryCount(
                category=item["category"],
                count=item["games_generated"],
                percentage=item["share_percentage"],
            )
            for item in categories[:5]
        ],
        engagement_trends=[EngagementTrendPoint(**point) for point in trends],
        recent_shared_activity=_to_activity_items(activity_rows),
    )


async def get_game_analytics(
    session: AsyncSession,
    user: User,
    period: AnalyticsPeriod | None,
    start_date: date | None,
    end_date: date | None,
) -> GameAnalyticsResponse:
    couple = await require_active_couple(session, user)
    date_range, start_dt, end_dt = resolve_date_range(period, start_date, end_date)
    overview = await repository.get_overview_counts(session, couple.id, start_dt, end_dt)
    categories = await repository.get_category_breakdown(session, couple.id, start_dt, end_dt)
    participation = await repository.get_participation_stats(session, couple.id, start_dt, end_dt)
    multi_game_metrics = await repository.get_multi_game_metrics(session, couple.id, start_dt, end_dt)

    return GameAnalyticsResponse(
        couple_id=couple.id,
        date_range=date_range,
        generated_count=overview["total_games_generated"],
        started_count=overview["total_games_started"],
        completed_count=overview["total_games_completed"],
        abandoned_count=overview["total_sessions_abandoned"],
        average_session_duration_seconds=overview["average_game_duration_seconds"],
        completion_rate=overview["game_completion_rate"],
        categories=[GameCategoryBreakdown(**item) for item in categories],
        participation=GameParticipationStats(**participation),
        **multi_game_metrics,
    )


async def get_activity_timeline(
    session: AsyncSession,
    user: User,
    period: AnalyticsPeriod | None,
    start_date: date | None,
    end_date: date | None,
    page: int,
    page_size: int,
) -> ActivityTimelineResponse:
    couple = await require_active_couple(session, user)
    date_range, start_dt, end_dt = resolve_date_range(period, start_date, end_date)
    rows, total = await repository.get_activity_page(
        session, couple.id, start_dt, end_dt, page=page, page_size=page_size
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return ActivityTimelineResponse(
        couple_id=couple.id,
        date_range=date_range,
        items=_to_activity_items(rows),
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )
