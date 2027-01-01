from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.modules.analytics.models import AnalyticsEventType
from app.modules.analytics.service import record_event
from app.modules.auth.schemas import RegisterRequest
from app.modules.users.models import User


async def register_user(session: AsyncSession, payload: RegisterRequest) -> User:
    email = str(payload.email).strip().lower()
    existing = await session.scalar(select(User.id).where(func.lower(User.email) == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        )
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None
    await session.refresh(user)
    await record_event(
        session,
        event_type=AnalyticsEventType.USER_REGISTERED,
        user_id=user.id,
        idempotency_key=f"user_registered:{user.id}",
    )
    return user


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User:
    user = await session.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    return user


def token_for_user(user: User) -> str:
    return create_access_token(user.id)
