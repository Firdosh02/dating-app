from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_session
from app.modules.couples.schemas import (
    AcceptInvitation,
    CoupleCreate,
    CoupleCreated,
    CoupleInvite,
    CoupleMemberRead,
    CoupleRead,
)
from app.modules.couples.service import accept_invitation, create_couple, get_invite, get_my_couple
from app.modules.users.models import User

router = APIRouter(prefix="/couples", tags=["couples"])


def _members_read(couple) -> list[CoupleMemberRead]:
    return [
        CoupleMemberRead(
            id=member.user.id,
            display_name=member.user.display_name,
            email=member.user.email,
            joined_at=member.joined_at,
        )
        for member in couple.members
        if member.is_active
    ]


@router.post("", response_model=CoupleCreated, status_code=status.HTTP_201_CREATED)
async def post_couple(
    payload: CoupleCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> CoupleCreated:
    couple = await create_couple(session, user, payload.name)
    return CoupleCreated(
        id=couple.id,
        name=couple.name,
        invite_code=couple.invite_code,
        members=_members_read(couple),
    )


@router.post("/invite", response_model=CoupleInvite)
async def post_invite(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
) -> CoupleInvite:
    couple = await get_invite(session, user)
    return CoupleInvite(id=couple.id, invite_code=couple.invite_code)


@router.post("/accept", response_model=CoupleRead)
async def post_accept(
    payload: AcceptInvitation,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> CoupleRead:
    couple = await accept_invitation(session, user, payload.invite_code)
    return CoupleRead(id=couple.id, name=couple.name, members=_members_read(couple))


@router.get("/me", response_model=CoupleRead)
async def get_couple_me(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
) -> CoupleRead:
    couple = await get_my_couple(session, user)
    return CoupleRead(id=couple.id, name=couple.name, members=_members_read(couple))
