from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.calls.models import ACTIVE_CALL_STATUSES, Call, CallStatus, CallWebhookEvent
from app.modules.users.models import User


async def get_call(db: AsyncSession, call_id: UUID, lock: bool = False) -> Call | None:
    stmt = select(Call).where(Call.id == call_id)
    if lock:
        stmt = stmt.with_for_update()
    return await db.scalar(stmt)


async def get_call_by_room(db: AsyncSession, room_name: str, lock: bool = False) -> Call | None:
    stmt = select(Call).where(Call.room_name == room_name)
    if lock:
        stmt = stmt.with_for_update()
    return await db.scalar(stmt)


async def get_active_call_for_couple(db: AsyncSession, couple_id: UUID) -> Call | None:
    return await db.scalar(
        select(Call).where(
            Call.couple_id == couple_id,
            Call.status.in_(ACTIVE_CALL_STATUSES),
        )
    )


async def get_active_call_for_user(db: AsyncSession, user_id: UUID) -> Call | None:
    return await db.scalar(
        select(Call)
        .where(
            or_(Call.caller_id == user_id, Call.receiver_id == user_id),
            Call.status.in_(ACTIVE_CALL_STATUSES),
        )
        .order_by(Call.created_at.desc())
    )


async def count_recent_outgoing_calls(
    db: AsyncSession, caller_id: UUID, since: datetime
) -> int:
    count = await db.scalar(
        select(func.count(Call.id)).where(
            Call.caller_id == caller_id,
            Call.created_at >= since,
        )
    )
    return int(count or 0)


async def list_expired_ringing_calls(db: AsyncSession, cutoff: datetime) -> list[Call]:
    return list(
        (
            await db.scalars(
                select(Call).where(
                    Call.status == CallStatus.RINGING.value,
                    Call.created_at <= cutoff,
                )
            )
        ).all()
    )


async def get_users_map(db: AsyncSession, user_ids: set[UUID]) -> dict[UUID, User]:
    if not user_ids:
        return {}
    users = (await db.scalars(select(User).where(User.id.in_(user_ids)))).all()
    return {u.id: u for u in users}


async def list_call_history(
    db: AsyncSession,
    *,
    user_id: UUID,
    filter_type: str,
    start_dt: datetime | None,
    end_dt: datetime | None,
    page: int,
    page_size: int,
) -> tuple[list[Call], int]:
    conditions = []
    if filter_type == "incoming":
        conditions.append(Call.receiver_id == user_id)
    elif filter_type == "outgoing":
        conditions.append(Call.caller_id == user_id)
    elif filter_type == "missed":
        conditions.append(or_(Call.caller_id == user_id, Call.receiver_id == user_id))
        conditions.append(Call.status == CallStatus.MISSED.value)
    elif filter_type == "declined":
        conditions.append(or_(Call.caller_id == user_id, Call.receiver_id == user_id))
        conditions.append(Call.status == CallStatus.DECLINED.value)
    else:
        conditions.append(or_(Call.caller_id == user_id, Call.receiver_id == user_id))

    if start_dt is not None:
        conditions.append(Call.created_at >= start_dt)
    if end_dt is not None:
        conditions.append(Call.created_at <= end_dt)

    total = int(
        (await db.scalar(select(func.count(Call.id)).where(*conditions))) or 0
    )
    offset = (page - 1) * page_size
    rows = list(
        (
            await db.scalars(
                select(Call)
                .where(*conditions)
                .order_by(Call.created_at.desc(), Call.id.desc())
                .limit(page_size)
                .offset(offset)
            )
        ).all()
    )
    return rows, total


async def get_call_analytics_for_couple(db: AsyncSession, couple_id: UUID) -> dict:
    total = int(
        (await db.scalar(select(func.count(Call.id)).where(Call.couple_id == couple_id))) or 0
    )
    completed = int(
        (
            await db.scalar(
                select(func.count(Call.id)).where(
                    Call.couple_id == couple_id, Call.status == CallStatus.ENDED.value
                )
            )
        )
        or 0
    )
    missed = int(
        (
            await db.scalar(
                select(func.count(Call.id)).where(
                    Call.couple_id == couple_id, Call.status == CallStatus.MISSED.value
                )
            )
        )
        or 0
    )
    declined = int(
        (
            await db.scalar(
                select(func.count(Call.id)).where(
                    Call.couple_id == couple_id, Call.status == CallStatus.DECLINED.value
                )
            )
        )
        or 0
    )
    avg_dur = await db.scalar(
        select(func.avg(Call.duration_seconds)).where(
            Call.couple_id == couple_id,
            Call.status == CallStatus.ENDED.value,
            Call.duration_seconds.is_not(None),
        )
    )
    return {
        "total_calls": total,
        "completed_calls": completed,
        "missed_calls": missed,
        "declined_calls": declined,
        "average_call_duration_seconds": round(float(avg_dur), 2) if avg_dur is not None else None,
    }


async def webhook_event_exists(db: AsyncSession, event_id: str) -> bool:
    if not event_id:
        return False
    return bool(
        await db.scalar(
            select(CallWebhookEvent.id).where(CallWebhookEvent.event_id == event_id)
        )
    )


def stage_webhook_event(
    db: AsyncSession,
    *,
    event_id: str,
    call_id: UUID | None,
    event_type: str,
    room_name: str | None,
) -> None:
    db.add(
        CallWebhookEvent(
            event_id=event_id,
            call_id=call_id,
            event_type=event_type,
            room_name=room_name,
        )
    )
