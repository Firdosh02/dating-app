import logging
import math
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.calls import livekit, permissions, repository
from app.modules.calls.models import Call, CallEndReason, CallStatus
from app.modules.calls.schemas import (
    CallAnalyticsSummary,
    CallHistoryFilter,
    CallHistoryResponse,
    CallRead,
    CallStatusResponse,
    CallTokenResponse,
    ParticipantSummary,
)
from app.modules.calls.ws import call_ws_manager
from app.modules.couples.models import CoupleMember
from app.modules.users.models import User

logger = logging.getLogger(__name__)

_MAX_CALLS_PER_MINUTE = 5


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _compute_duration(accepted_at: datetime | None, ended_at: datetime) -> int | None:
    acc = _utc(accepted_at)
    end = _utc(ended_at)
    if acc is None or end is None:
        return None
    return max(0, int((end - acc).total_seconds()))


async def _serialize_call(db: AsyncSession, call: Call) -> CallRead:
    users = await repository.get_users_map(db, {call.caller_id, call.receiver_id})
    caller = users.get(call.caller_id)
    receiver = users.get(call.receiver_id)
    return CallRead(
        id=call.id,
        couple_id=call.couple_id,
        caller_id=call.caller_id,
        receiver_id=call.receiver_id,
        room_name=call.room_name,
        call_type="audio",
        status=call.status,  # type: ignore[arg-type]
        created_at=call.created_at,
        accepted_at=call.accepted_at,
        ended_at=call.ended_at,
        duration_seconds=call.duration_seconds,
        end_reason=call.end_reason,  # type: ignore[arg-type]
        last_state_update=call.last_state_update,
        caller=ParticipantSummary(id=caller.id, display_name=caller.display_name)
        if caller
        else None,
        receiver=ParticipantSummary(id=receiver.id, display_name=receiver.display_name)
        if receiver
        else None,
    )


def _status_payload(call: Call) -> dict[str, Any]:
    return {
        "call_id": str(call.id),
        "couple_id": str(call.couple_id),
        "caller_id": str(call.caller_id),
        "receiver_id": str(call.receiver_id),
        "call_type": call.call_type,
        "status": call.status,
        "created_at": _utc(call.created_at).isoformat() if call.created_at else None,
        "accepted_at": _utc(call.accepted_at).isoformat() if call.accepted_at else None,
        "ended_at": _utc(call.ended_at).isoformat() if call.ended_at else None,
        "duration_seconds": call.duration_seconds,
        "end_reason": call.end_reason,
    }


def _is_ring_expired(call: Call) -> bool:
    if call.status != CallStatus.RINGING.value or call.created_at is None:
        return False
    created = _utc(call.created_at)
    assert created is not None
    return datetime.now(UTC) >= created + timedelta(seconds=settings.call_ring_timeout_seconds)


async def _mark_missed_if_expired(db: AsyncSession, call: Call) -> bool:
    if not _is_ring_expired(call):
        return False
    now = datetime.now(UTC)
    call.status = CallStatus.MISSED.value
    call.ended_at = now
    call.end_reason = CallEndReason.MISSED.value
    call.last_state_update = now
    await db.commit()
    await db.refresh(call)
    payload = _status_payload(call)
    await call_ws_manager.emit_to_users(
        [call.caller_id, call.receiver_id], "call_missed", payload
    )
    return True


async def expire_ringing_calls(db: AsyncSession) -> int:
    """Recover expired ringing calls (safe across restarts and concurrent workers)."""
    cutoff = datetime.now(UTC) - timedelta(seconds=settings.call_ring_timeout_seconds)
    expired = await repository.list_expired_ringing_calls(db, cutoff)
    count = 0
    for candidate in expired:
        locked = await repository.get_call(db, candidate.id, lock=True)
        if locked is not None and await _mark_missed_if_expired(db, locked):
            count += 1
    return count


async def create_call(
    db: AsyncSession, caller: User, metadata: dict[str, Any] | None = None
) -> CallRead:
    couple_id, partner = await permissions.resolve_active_couple_and_partner(db, caller)

    # Recover any stale ringing call first
    existing_couple = await repository.get_active_call_for_couple(db, couple_id)
    if existing_couple is not None:
        await _mark_missed_if_expired(db, existing_couple)

    # Basic call-spam rate limit
    one_minute_ago = datetime.now(UTC) - timedelta(seconds=60)
    recent_count = await repository.count_recent_outgoing_calls(db, caller.id, one_minute_ago)
    if recent_count >= _MAX_CALLS_PER_MINUTE:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many call attempts. Please wait a moment and try again.",
        )

    # Check if caller or partner is already in a call
    active_couple = await repository.get_active_call_for_couple(db, couple_id)
    if active_couple is not None:
        await call_ws_manager.emit_to_user(
            caller.id, "partner_busy", {"call_id": str(active_couple.id)}
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A call is already ringing or active for your couple",
        )

    partner_active = await repository.get_active_call_for_user(db, partner.id)
    if partner_active is not None:
        await call_ws_manager.emit_to_user(
            caller.id, "partner_busy", {"call_id": str(partner_active.id)}
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your partner is currently in another call",
        )

    now = datetime.now(UTC)
    room_name = f"together-call-{couple_id.hex[:8]}-{uuid4().hex[:12]}"
    call = Call(
        couple_id=couple_id,
        caller_id=caller.id,
        receiver_id=partner.id,
        room_name=room_name,
        call_type="audio",
        status=CallStatus.RINGING.value,
        last_state_update=now,
        metadata_json=metadata or {},
    )
    db.add(call)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A call is already ringing or active for your couple",
        ) from None
    await db.refresh(call)

    logger.info(
        "Call created call_id=%s couple_id=%s status=%s",
        call.id,
        call.couple_id,
        call.status,
    )

    incoming_payload = {
        **_status_payload(call),
        "caller_display_name": caller.display_name,
        "caller_avatar_url": None,
    }
    await call_ws_manager.emit_to_user(partner.id, "incoming_call", incoming_payload)
    await call_ws_manager.emit_to_user(caller.id, "outgoing_call_started", _status_payload(call))
    return await _serialize_call(db, call)


async def get_active_call(db: AsyncSession, user: User) -> CallRead | None:
    call = await repository.get_active_call_for_user(db, user.id)
    if call is None:
        return None
    if await _mark_missed_if_expired(db, call):
        return None
    return await _serialize_call(db, call)


async def get_call_detail(db: AsyncSession, call_id: UUID, user: User) -> CallRead:
    call = await repository.get_call(db, call_id)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_call_participant(call, user.id)
    await _mark_missed_if_expired(db, call)
    return await _serialize_call(db, call)


async def get_call_status(db: AsyncSession, call_id: UUID, user: User) -> CallStatusResponse:
    call = await repository.get_call(db, call_id)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_call_participant(call, user.id)
    await _mark_missed_if_expired(db, call)
    return CallStatusResponse(
        id=call.id,
        status=call.status,  # type: ignore[arg-type]
        accepted_at=call.accepted_at,
        ended_at=call.ended_at,
        duration_seconds=call.duration_seconds,
        end_reason=call.end_reason,  # type: ignore[arg-type]
        last_state_update=call.last_state_update,
    )


async def accept_call(db: AsyncSession, call_id: UUID, user: User) -> CallRead:
    call = await repository.get_call(db, call_id, lock=True)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_receiver(call, user.id)
    if await _mark_missed_if_expired(db, call):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Call has already timed out")
    if call.status == CallStatus.ACCEPTED.value:
        return await _serialize_call(db, call)
    if call.status != CallStatus.RINGING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot accept a call with status '{call.status}'",
        )
    now = datetime.now(UTC)
    call.status = CallStatus.ACCEPTED.value
    call.accepted_at = now
    call.last_state_update = now
    await db.commit()
    await db.refresh(call)

    logger.info("Call accepted call_id=%s", call.id)
    payload = _status_payload(call)
    await call_ws_manager.emit_to_users([call.caller_id, call.receiver_id], "call_accepted", payload)
    await call_ws_manager.emit_to_users(
        [call.caller_id, call.receiver_id], "call_state_updated", payload
    )
    return await _serialize_call(db, call)


async def decline_call(db: AsyncSession, call_id: UUID, user: User) -> CallRead:
    call = await repository.get_call(db, call_id, lock=True)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_receiver(call, user.id)
    if call.status == CallStatus.DECLINED.value:
        return await _serialize_call(db, call)
    if call.status != CallStatus.RINGING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot decline a call with status '{call.status}'",
        )
    now = datetime.now(UTC)
    call.status = CallStatus.DECLINED.value
    call.ended_at = now
    call.end_reason = CallEndReason.DECLINED.value
    call.last_state_update = now
    await db.commit()
    await db.refresh(call)

    logger.info("Call declined call_id=%s", call.id)
    payload = _status_payload(call)
    await call_ws_manager.emit_to_users([call.caller_id, call.receiver_id], "call_declined", payload)
    return await _serialize_call(db, call)


async def cancel_call(db: AsyncSession, call_id: UUID, user: User) -> CallRead:
    call = await repository.get_call(db, call_id, lock=True)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_caller(call, user.id)
    if call.status == CallStatus.CANCELLED.value:
        return await _serialize_call(db, call)
    if call.status != CallStatus.RINGING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel a call with status '{call.status}'",
        )
    now = datetime.now(UTC)
    call.status = CallStatus.CANCELLED.value
    call.ended_at = now
    call.end_reason = CallEndReason.CALLER_ENDED.value
    call.last_state_update = now
    await db.commit()
    await db.refresh(call)

    logger.info("Call cancelled call_id=%s", call.id)
    payload = _status_payload(call)
    await call_ws_manager.emit_to_users([call.caller_id, call.receiver_id], "call_cancelled", payload)
    return await _serialize_call(db, call)


async def end_call(db: AsyncSession, call_id: UUID, user: User) -> CallRead:
    call = await repository.get_call(db, call_id, lock=True)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_call_participant(call, user.id)
    if call.status == CallStatus.ENDED.value:
        return await _serialize_call(db, call)
    if call.status != CallStatus.ACCEPTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot end a call with status '{call.status}'",
        )
    now = datetime.now(UTC)
    call.status = CallStatus.ENDED.value
    call.ended_at = now
    call.duration_seconds = _compute_duration(call.accepted_at, now)
    call.end_reason = (
        CallEndReason.CALLER_ENDED.value
        if user.id == call.caller_id
        else CallEndReason.RECEIVER_ENDED.value
    )
    call.last_state_update = now
    await db.commit()
    await db.refresh(call)

    logger.info(
        "Call ended call_id=%s reason=%s duration_seconds=%s",
        call.id,
        call.end_reason,
        call.duration_seconds,
    )
    payload = _status_payload(call)
    await call_ws_manager.emit_to_users([call.caller_id, call.receiver_id], "call_ended", payload)
    await livekit.delete_room(call.room_name)
    return await _serialize_call(db, call)


async def issue_call_token(db: AsyncSession, call_id: UUID, user: User) -> CallTokenResponse:
    call = await repository.get_call(db, call_id)
    if call is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Call not found")
    permissions.ensure_call_participant(call, user.id)
    if call.status != CallStatus.ACCEPTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Call tokens are only available for accepted active calls",
        )
    token, expires_at, server_url = livekit.generate_participant_token(
        room_name=call.room_name,
        user_id=user.id,
        display_name=user.display_name,
    )
    return CallTokenResponse(
        call_id=call.id,
        livekit_url=server_url,
        room_name=call.room_name,
        token=token,
        expires_at=expires_at,
    )


async def get_call_history(
    db: AsyncSession,
    *,
    user: User,
    filter_type: CallHistoryFilter,
    start_date: date | None,
    end_date: date | None,
    page: int,
    page_size: int,
) -> CallHistoryResponse:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="start_date must be on or before end_date",
        )
    start_dt = datetime.combine(start_date, time.min, tzinfo=UTC) if start_date else None
    end_dt = datetime.combine(end_date, time.max, tzinfo=UTC) if end_date else None
    rows, total = await repository.list_call_history(
        db,
        user_id=user.id,
        filter_type=filter_type,
        start_dt=start_dt,
        end_dt=end_dt,
        page=page,
        page_size=page_size,
    )
    items = [await _serialize_call(db, call) for call in rows]
    return CallHistoryResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


async def get_call_analytics(db: AsyncSession, user: User) -> CallAnalyticsSummary:
    couple_id = await db.scalar(
        select(CoupleMember.couple_id).where(
            CoupleMember.user_id == user.id,
            CoupleMember.is_active.is_(True),
        )
    )
    if couple_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active couple membership is required to view call analytics",
        )
    data = await repository.get_call_analytics_for_couple(db, couple_id)
    return CallAnalyticsSummary(**data)


async def handle_livekit_webhook(
    db: AsyncSession, raw_body: str, auth_header: str
) -> dict[str, Any]:
    event_data = livekit.verify_webhook(raw_body, auth_header)
    event_id: str = event_data["event_id"]
    event_type: str = event_data["event"]
    room_name: str | None = event_data["room_name"]
    participant_identity: str | None = event_data["participant_identity"]

    if event_id and await repository.webhook_event_exists(db, event_id):
        return {"ok": True, "duplicate": True}

    call = (
        await repository.get_call_by_room(db, room_name, lock=True)
        if room_name
        else None
    )

    if event_id:
        repository.stage_webhook_event(
            db,
            event_id=event_id,
            call_id=call.id if call else None,
            event_type=event_type,
            room_name=room_name,
        )

    if call is None:
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return {"ok": True, "duplicate": True}
        return {"ok": True, "ignored": True}

    now = datetime.now(UTC)
    emit_event: str | None = None

    if event_type == "participant_joined":
        meta = dict(call.metadata_json or {})
        had_disconnect = bool(meta.pop("disconnected_participants", None))
        call.metadata_json = meta
        call.last_state_update = now
        if had_disconnect:
            emit_event = "call_reconnected"
    elif event_type == "participant_left":
        # Do NOT end the call on temporary disconnect; record timestamp for grace period.
        meta = dict(call.metadata_json or {})
        disconnected = dict(meta.get("disconnected_participants") or {})
        if participant_identity:
            disconnected[participant_identity] = now.isoformat()
        meta["disconnected_participants"] = disconnected
        meta["reconnect_grace_seconds"] = settings.call_reconnect_grace_seconds
        call.metadata_json = meta
        call.last_state_update = now
        if call.status == CallStatus.ACCEPTED.value:
            emit_event = "call_reconnecting"
    elif event_type == "room_finished":
        if call.status == CallStatus.ACCEPTED.value:
            call.status = CallStatus.ENDED.value
            call.ended_at = now
            call.duration_seconds = _compute_duration(call.accepted_at, now)
            call.end_reason = CallEndReason.ROOM_FINISHED.value
            call.last_state_update = now
            emit_event = "call_ended"
        elif call.status == CallStatus.RINGING.value:
            call.status = CallStatus.MISSED.value
            call.ended_at = now
            call.end_reason = CallEndReason.SYSTEM_TIMEOUT.value
            call.last_state_update = now
            emit_event = "call_missed"

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return {"ok": True, "duplicate": True}

    await db.refresh(call)
    if emit_event is not None:
        payload = {
            **_status_payload(call),
            "participant_identity": participant_identity,
        }
        await call_ws_manager.emit_to_users(
            [call.caller_id, call.receiver_id], emit_event, payload
        )
    return {"ok": True, "event": event_type, "call_id": str(call.id)}
