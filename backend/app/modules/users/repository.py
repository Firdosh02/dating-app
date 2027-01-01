from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.users.models import User, UserInterest


async def get_user_profile(session: AsyncSession, user_id) -> User | None:
    return await session.scalar(
        select(User)
        .options(selectinload(User.interests).selectinload(UserInterest.interest))
        .where(User.id == user_id)
    )
