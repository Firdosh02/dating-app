from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()


@router.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@router.get(f"{settings.api_v1_prefix}/health", tags=["health"])
async def api_health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
