from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics.models import AnalyticsEventType
from app.modules.analytics.service import get_user_active_couple_id, record_event
from app.modules.interests.models import Interest
from app.modules.users.models import User, UserInterest
from app.modules.users.repository import get_user_profile


async def load_profile(session: AsyncSession, user_id) -> User:
    user = await get_user_profile(session, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


async def update_profile(session: AsyncSession, user: User, display_name: str | None) -> User:
    if display_name is not None:
        user.display_name = display_name.strip()
    await session.commit()
    return await load_profile(session, user.id)


async def update_interests(session: AsyncSession, user: User, slugs: list[str]) -> User:
    normalized = list(dict.fromkeys(slug.strip().lower() for slug in slugs))
    interests = (
        list((await session.scalars(select(Interest).where(Interest.slug.in_(normalized)))).all())
        if normalized
        else []
    )
    found = {interest.slug for interest in interests}
    unknown = sorted(set(normalized) - found)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Unknown interests", "interests": unknown},
        )
    await session.execute(UserInterest.__table__.delete().where(UserInterest.user_id == user.id))
    session.add_all(
        UserInterest(user_id=user.id, interest_id=interest.id) for interest in interests
    )
    await session.commit()
    couple_id = await get_user_active_couple_id(session, user.id)
    await record_event(
        session,
        event_type=AnalyticsEventType.INTERESTS_UPDATED,
        couple_id=couple_id,
        user_id=user.id,
        metadata={"interest_count": len(interests), "interests": sorted(found)},
    )
    return await load_profile(session, user.id)
