from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Integer, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics.models import AnalyticsEventType, InteractionEvent
from app.modules.couples.models import Couple, CoupleMember
from app.modules.games.models import Game
from app.modules.sessions.models import Answer, GameSession, SessionParticipant
from app.modules.users.models import User


def _event_date_filters(
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
):
    conditions = [InteractionEvent.couple_id == couple_id]
    if start_dt is not None:
        conditions.append(InteractionEvent.created_at >= start_dt)
    if end_dt is not None:
        conditions.append(InteractionEvent.created_at <= end_dt)
    return conditions


def _session_date_filters(
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
):
    conditions = [GameSession.couple_id == couple_id]
    if start_dt is not None:
        conditions.append(GameSession.created_at >= start_dt)
    if end_dt is not None:
        conditions.append(GameSession.created_at <= end_dt)
    return conditions


def _game_date_filters(
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
):
    conditions = [Game.couple_id == couple_id]
    if start_dt is not None:
        conditions.append(Game.created_at >= start_dt)
    if end_dt is not None:
        conditions.append(Game.created_at <= end_dt)
    return conditions


def _normalize_dt(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


async def get_active_couple_for_user(session: AsyncSession, user_id: UUID) -> Couple | None:
    return await session.scalar(
        select(Couple)
        .join(CoupleMember, CoupleMember.couple_id == Couple.id)
        .where(CoupleMember.user_id == user_id, CoupleMember.is_active.is_(True))
    )


async def get_overview_counts(
    session: AsyncSession,
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> dict:
    # Aggregate games generated from authoritative Game table (works even for pre-analytics games)
    games_generated = (
        await session.scalar(
            select(func.count(Game.id)).where(*_game_date_filters(couple_id, start_dt, end_dt))
        )
        or 0
    )

    # Aggregate session statuses directly from GameSession table
    session_row = (
        await session.execute(
            select(
                func.sum(
                    case(
                        (
                            GameSession.status.in_(("active", "completed", "abandoned")),
                            1,
                        ),
                        else_=0,
                    )
                ).label("started"),
                func.sum(case((GameSession.status == "completed", 1), else_=0)).label("completed"),
                func.sum(case((GameSession.status == "abandoned", 1), else_=0)).label("abandoned"),
            ).where(*_session_date_filters(couple_id, start_dt, end_dt))
        )
    ).one()

    games_started = int(session_row.started or 0)
    games_completed = int(session_row.completed or 0)
    sessions_abandoned = int(session_row.abandoned or 0)

    # Count questions answered from Answer table scoped to this couple's sessions
    answer_conditions = [GameSession.couple_id == couple_id]
    if start_dt is not None:
        answer_conditions.append(Answer.created_at >= start_dt)
    if end_dt is not None:
        answer_conditions.append(Answer.created_at <= end_dt)
    questions_answered = (
        await session.scalar(
            select(func.count(Answer.id))
            .join(GameSession, GameSession.id == Answer.session_id)
            .where(*answer_conditions)
        )
        or 0
    )

    # Calculate average duration across completed sessions in a dialect-safe way
    # using SQL where possible (only fetching (started_at, completed_at) tuples for completed sessions).
    duration_rows = (
        await session.execute(
            select(GameSession.started_at, GameSession.completed_at).where(
                *_session_date_filters(couple_id, start_dt, end_dt),
                GameSession.status == "completed",
                GameSession.started_at.is_not(None),
                GameSession.completed_at.is_not(None),
            )
        )
    ).all()

    durations: list[float] = []
    for started_at, completed_at in duration_rows:
        s_dt = _normalize_dt(started_at)
        c_dt = _normalize_dt(completed_at)
        if s_dt and c_dt and c_dt >= s_dt:
            durations.append((c_dt - s_dt).total_seconds())

    avg_duration = round(sum(durations) / len(durations), 2) if durations else None
    completion_rate = (
        round((games_completed / games_started) * 100, 1) if games_started > 0 else 0.0
    )

    return {
        "total_games_generated": int(games_generated),
        "total_games_started": games_started,
        "total_games_completed": games_completed,
        "total_questions_answered": int(questions_answered),
        "total_sessions_abandoned": sessions_abandoned,
        "average_game_duration_seconds": avg_duration,
        "game_completion_rate": completion_rate,
    }


async def get_category_breakdown(
    session: AsyncSession,
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> list[dict]:
    game_conditions = _game_date_filters(couple_id, start_dt, end_dt)
    rows = (
        await session.execute(
            select(
                Game.category.label("category"),
                func.count(func.distinct(Game.id)).label("generated"),
                func.sum(
                    case(
                        (
                            GameSession.status.in_(("active", "completed", "abandoned")),
                            1,
                        ),
                        else_=0,
                    )
                ).label("started"),
                func.sum(case((GameSession.status == "completed", 1), else_=0)).label("completed"),
                func.sum(case((GameSession.status == "abandoned", 1), else_=0)).label("abandoned"),
            )
            .outerjoin(
                GameSession,
                (GameSession.game_id == Game.id) & (GameSession.couple_id == couple_id),
            )
            .where(*game_conditions)
            .group_by(Game.category)
            .order_by(func.count(func.distinct(Game.id)).desc(), Game.category.asc())
        )
    ).all()

    # Durations per category for completed sessions
    dur_rows = (
        await session.execute(
            select(Game.category, GameSession.started_at, GameSession.completed_at)
            .join(GameSession, GameSession.game_id == Game.id)
            .where(
                *_session_date_filters(couple_id, start_dt, end_dt),
                GameSession.status == "completed",
                GameSession.started_at.is_not(None),
                GameSession.completed_at.is_not(None),
            )
        )
    ).all()

    category_durations: dict[str, list[float]] = {}
    for category, started_at, completed_at in dur_rows:
        s_dt = _normalize_dt(started_at)
        c_dt = _normalize_dt(completed_at)
        if s_dt and c_dt and c_dt >= s_dt:
            category_durations.setdefault(category, []).append((c_dt - s_dt).total_seconds())

    total_generated = sum(int(row.generated or 0) for row in rows)
    result: list[dict] = []
    for row in rows:
        generated = int(row.generated or 0)
        started = int(row.started or 0)
        completed = int(row.completed or 0)
        abandoned = int(row.abandoned or 0)
        durs = category_durations.get(row.category, [])
        avg_dur = round(sum(durs) / len(durs), 2) if durs else None
        result.append(
            {
                "category": row.category,
                "games_generated": generated,
                "games_started": started,
                "games_completed": completed,
                "games_abandoned": abandoned,
                "completion_rate": round((completed / started) * 100, 1) if started > 0 else 0.0,
                "average_duration_seconds": avg_dur,
                "share_percentage": (
                    round((generated / total_generated) * 100, 1) if total_generated > 0 else 0.0
                ),
            }
        )
    return result


async def get_participation_stats(
    session: AsyncSession,
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> dict:
    subq = (
        select(
            GameSession.id.label("session_id"),
            func.count(SessionParticipant.id).label("participant_count"),
        )
        .outerjoin(SessionParticipant, SessionParticipant.session_id == GameSession.id)
        .where(*_session_date_filters(couple_id, start_dt, end_dt))
        .group_by(GameSession.id)
        .subquery()
    )

    row = (
        await session.execute(
            select(
                func.count(subq.c.session_id).label("total"),
                func.sum(case((subq.c.participant_count >= 2, 1), else_=0)).label("two_partner"),
                func.sum(case((subq.c.participant_count == 1, 1), else_=0)).label("solo"),
            )
        )
    ).one()

    total = int(row.total or 0)
    two_partner = int(row.two_partner or 0)
    solo = int(row.solo or 0)
    rate = round((two_partner / total) * 100, 1) if total > 0 else 0.0

    return {
        "total_sessions": total,
        "two_partner_sessions": two_partner,
        "solo_sessions": solo,
        "participation_rate": rate,
    }


async def get_multi_game_metrics(
    session: AsyncSession,
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> dict:
    game_rows = (await session.execute(
        select(Game.game_type, Game.generation_type).where(
            *_game_date_filters(couple_id, start_dt, end_dt)
        )
    )).all()
    games_by_type: dict[str, int] = {}
    generation_modes: dict[str, int] = {}
    for game_type, generation_type in game_rows:
        games_by_type[game_type] = games_by_type.get(game_type, 0) + 1
        generation_modes[generation_type] = generation_modes.get(generation_type, 0) + 1

    session_rows = (await session.execute(
        select(Game.game_type, GameSession.results)
        .join(GameSession, GameSession.game_id == Game.id)
        .where(
            GameSession.couple_id == couple_id,
            GameSession.status == "completed",
            *(_session_date_filters(couple_id, start_dt, end_dt)),
        )
    )).all()
    correct = total = completed_prompts = passed_prompts = 0
    for game_type, results in session_rows:
        result = results or {}
        if game_type == "guess_your_partner":
            correct += int(result.get("correct_predictions", 0))
            total += int(result.get("total_predictions", 0))
        elif game_type == "truth_or_dare":
            completed_prompts += int(result.get("completed_prompts", 0))
            passed_prompts += int(result.get("passed_prompts", 0))
    return {
        "games_by_type": games_by_type,
        "generation_modes": generation_modes,
        "guess_prediction_accuracy_percent": round(100 * correct / total, 1) if total else 0.0,
        "truth_or_dare_completed_prompts": completed_prompts,
        "truth_or_dare_passed_prompts": passed_prompts,
    }


async def get_engagement_trends(
    session: AsyncSession,
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
) -> list[dict]:
    day_col = func.date(InteractionEvent.created_at)
    rows = (
        await session.execute(
            select(
                day_col.label("day"),
                func.sum(
                    cast(InteractionEvent.event_type == AnalyticsEventType.GAME_STARTED, Integer)
                ).label("games_started"),
                func.sum(
                    cast(InteractionEvent.event_type == AnalyticsEventType.GAME_COMPLETED, Integer)
                ).label("games_completed"),
                func.sum(
                    cast(InteractionEvent.event_type == AnalyticsEventType.GAME_ABANDONED, Integer)
                ).label("games_abandoned"),
                func.sum(
                    cast(
                        InteractionEvent.event_type == AnalyticsEventType.QUESTION_ANSWERED,
                        Integer,
                    )
                ).label("questions_answered"),
            )
            .where(*_event_date_filters(couple_id, start_dt, end_dt))
            .group_by(day_col)
            .order_by(day_col.asc())
        )
    ).all()

    return [
        {
            "date": str(row.day),
            "games_started": int(row.games_started or 0),
            "games_completed": int(row.games_completed or 0),
            "games_abandoned": int(row.games_abandoned or 0),
            "questions_answered": int(row.questions_answered or 0),
        }
        for row in rows
        if row.day is not None
    ]


async def get_activity_page(
    session: AsyncSession,
    couple_id: UUID,
    start_dt: datetime | None,
    end_dt: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[InteractionEvent, Game | None, User | None]], int]:
    conditions = _event_date_filters(couple_id, start_dt, end_dt)
    total = (
        await session.scalar(
            select(func.count(InteractionEvent.id)).where(*conditions)
        )
        or 0
    )
    offset = (page - 1) * page_size
    rows = (
        await session.execute(
            select(InteractionEvent, Game, User)
            .outerjoin(Game, Game.id == InteractionEvent.game_id)
            .outerjoin(User, User.id == InteractionEvent.user_id)
            .where(*conditions)
            .order_by(InteractionEvent.created_at.desc(), InteractionEvent.id.desc())
            .limit(page_size)
            .offset(offset)
        )
    ).all()
    return list(rows), int(total)
