import secrets
import string
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.analytics.models import AnalyticsEventType
from app.modules.analytics.service import record_event
from app.modules.couples.models import Couple, CoupleMember
from app.modules.users.models import User

_CODE_ALPHABET = string.ascii_uppercase + string.digits


def _new_invite_code() -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(10))


async def _active_membership(session: AsyncSession, user_id: UUID) -> CoupleMember | None:
    return await session.scalar(
        select(CoupleMember).where(
            CoupleMember.user_id == user_id, CoupleMember.is_active.is_(True)
        )
    )


async def _couple_with_members(session: AsyncSession, couple_id: UUID) -> Couple:
    couple = await session.scalar(
        select(Couple)
        .options(selectinload(Couple.members).selectinload(CoupleMember.user))
        .where(Couple.id == couple_id)
    )
    if couple is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Couple not found")
    return couple


async def create_couple(session: AsyncSession, user: User, name: str) -> Couple:
    if await _active_membership(session, user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User already belongs to an active couple"
        )
    couple = Couple(name=name.strip(), invite_code=_new_invite_code())
    couple.members.append(CoupleMember(user_id=user.id))
    session.add(couple)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User already belongs to an active couple"
        ) from None
    couple_id = couple.id
    user_id = user.id
    await record_event(
        session,
        event_type=AnalyticsEventType.COUPLE_CREATED,
        couple_id=couple_id,
        user_id=user_id,
        idempotency_key=f"couple_created:{couple_id}",
    )
    return await _couple_with_members(session, couple_id)


async def get_invite(session: AsyncSession, user: User) -> Couple:
    membership = await _active_membership(session, user.id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active couple not found")
    couple = await _couple_with_members(session, membership.couple_id)
    if not any(member.is_active and member.user_id == user.id for member in couple.members):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not an active couple member"
        )
    return couple


async def accept_invitation(session: AsyncSession, user: User, invite_code: str) -> Couple:
    if await _active_membership(session, user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User already belongs to an active couple"
        )
    # Lock the parent row so concurrent accepts serialize before counting active members.
    couple = await session.scalar(
        select(Couple).where(Couple.invite_code == invite_code.upper()).with_for_update()
    )
    if couple is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")
    member_count = await session.scalar(
        select(func.count())
        .select_from(CoupleMember)
        .where(CoupleMember.couple_id == couple.id, CoupleMember.is_active.is_(True))
    )
    if member_count >= 2:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Couple already has two active members"
        )
    session.add(CoupleMember(couple_id=couple.id, user_id=user.id))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="User or couple membership already exists"
        ) from None
    couple_id = couple.id
    user_id = user.id
    await record_event(
        session,
        event_type=AnalyticsEventType.PARTNER_JOINED,
        couple_id=couple_id,
        user_id=user_id,
        idempotency_key=f"partner_joined:{couple_id}:{user_id}",
    )
    return await _couple_with_members(session, couple_id)


async def get_my_couple(session: AsyncSession, user: User) -> Couple:
    return await get_invite(session, user)
