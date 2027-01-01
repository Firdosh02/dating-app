from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_session
from app.modules.users.models import User
from app.modules.users.schemas import InterestsUpdate, UserProfile, UserUpdate
from app.modules.users.service import load_profile, update_interests, update_profile

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserProfile)
async def get_me(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
) -> UserProfile:
    return UserProfile.model_validate(await load_profile(session, user.id))


@router.patch("/me", response_model=UserProfile)
async def patch_me(
    payload: UserUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> UserProfile:
    return UserProfile.model_validate(await update_profile(session, user, payload.display_name))


@router.put("/interests", response_model=UserProfile)
async def put_interests(
    payload: InterestsUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> UserProfile:
    return UserProfile.model_validate(await update_interests(session, user, payload.interests))
