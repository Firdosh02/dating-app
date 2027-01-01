from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_session
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserSummary
from app.modules.auth.service import authenticate_user, register_user, token_for_user

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    user = await register_user(session, payload)
    return TokenResponse(access_token=token_for_user(user), user=UserSummary.model_validate(user))


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    user = await authenticate_user(session, str(payload.email), payload.password)
    return TokenResponse(access_token=token_for_user(user), user=UserSummary.model_validate(user))
