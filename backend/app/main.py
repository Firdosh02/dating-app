import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.calls.router import router as calls_router
from app.modules.calls.router import ws_router as calls_ws_router
from app.modules.calls.service import expire_ringing_calls
from app.modules.calls.ws import call_ws_manager
from app.modules.couples.router import router as couples_router
from app.modules.games.router import router as games_router
from app.modules.sessions.router import router as sessions_router
from app.modules.users.router import router as users_router
from app.websocket.manager import manager
from app.websocket.router import router as websocket_router

logger = logging.getLogger(__name__)


async def _call_timeout_sweeper() -> None:
    while True:
        await asyncio.sleep(5)
        try:
            async with AsyncSessionLocal() as db:
                await expire_ringing_calls(db)
        except Exception:
            logger.exception("Error while expiring timed-out calls")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await manager.start()
    await call_ws_manager.start()
    sweeper = asyncio.create_task(_call_timeout_sweeper())
    try:
        yield
    finally:
        sweeper.cancel()
        try:
            await sweeper
        except asyncio.CancelledError:
            pass
        await call_ws_manager.stop()
        await manager.stop()


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health_router)
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(users_router, prefix=settings.api_v1_prefix)
app.include_router(couples_router, prefix=settings.api_v1_prefix)
app.include_router(games_router, prefix=settings.api_v1_prefix)
app.include_router(sessions_router, prefix=settings.api_v1_prefix)
app.include_router(analytics_router, prefix=settings.api_v1_prefix)
app.include_router(calls_router, prefix=settings.api_v1_prefix)
app.include_router(websocket_router, prefix=f"{settings.api_v1_prefix}/ws")
app.include_router(calls_ws_router, prefix=f"{settings.api_v1_prefix}/ws")
