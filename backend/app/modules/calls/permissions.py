from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.calls.models import Call
from app.modules.couples.models import CoupleMember
from app.modules.users.models import User


async def resolve_active_couple_and_partner(
    db: AsyncSession, caller: User
) -> tuple[UUID, User]:
    membership = await db.scalar(
        select(CoupleMember).where(
            CoupleMember.user_id == caller.id,
            CoupleMember.is_active.is_(True),
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active couple membership is required to start a call",
        )
    partner_member = await db.scalar(
        select(CoupleMember).where(
            CoupleMember.couple_id == membership.couple_id,
            CoupleMember.user_id != caller.id,
            CoupleMember.is_active.is_(True),
        )
    )
    if partner_member is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your partner has not joined your couple space yet",
        )
    partner = await db.get(User, partner_member.user_id)
    if partner is None or not partner.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Partner account is unavailable",
        )
    return membership.couple_id, partner


def ensure_call_participant(call: Call, user_id: UUID) -> None:
    if user_id not in (call.caller_id, call.receiver_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a participant of this call",
        )


def ensure_caller(call: Call, user_id: UUID) -> None:
    if call.caller_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the caller can perform this action",
        )


def ensure_receiver(call: Call, user_id: UUID) -> None:
    if call.receiver_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the receiver can perform this action",
        )
