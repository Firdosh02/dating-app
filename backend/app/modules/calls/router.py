from datetime import date
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Header,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_session
from app.core.security import decode_access_token
from app.modules.calls import service
from app.modules.calls.schemas import (
    CallAnalyticsSummary,
    CallHistoryFilter,
    CallHistoryResponse,
    CallRead,
    CallStatusResponse,
    CallTokenResponse,
    CreateCallRequest,
)
from app.modules.calls.ws import call_ws_manager
from app.modules.users.models import User

router = APIRouter(prefix="/calls", tags=["voice calls"])
ws_router = APIRouter(tags=["voice calls"])


@router.post("", response_model=CallRead, status_code=status.HTTP_201_CREATED)
async def post_create_call(
    payload: CreateCallRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead:
    return await service.create_call(db, user, metadata=payload.metadata)


@router.get("/active", response_model=CallRead | None)
async def get_active_call(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead | None:
    return await service.get_active_call(db, user)


@router.get("/history", response_model=CallHistoryResponse)
async def get_call_history(
    filter: CallHistoryFilter = Query(default="all"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallHistoryResponse:
    return await service.get_call_history(
        db,
        user=user,
        filter_type=filter,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get("/analytics", response_model=CallAnalyticsSummary)
async def get_call_analytics(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallAnalyticsSummary:
    return await service.get_call_analytics(db, user)


@router.post("/webhook")
async def post_livekit_webhook(
    request: Request,
    authorization: str = Header(default=""),
    db: AsyncSession = Depends(get_session),
) -> dict:
    raw_body = (await request.body()).decode("utf-8")
    return await service.handle_livekit_webhook(db, raw_body, authorization)


@router.get("/{call_id}", response_model=CallRead)
async def get_call_detail(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead:
    return await service.get_call_detail(db, call_id, user)


@router.get("/{call_id}/status", response_model=CallStatusResponse)
async def get_call_status(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallStatusResponse:
    return await service.get_call_status(db, call_id, user)


@router.post("/{call_id}/accept", response_model=CallRead)
async def post_accept_call(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead:
    return await service.accept_call(db, call_id, user)


@router.post("/{call_id}/decline", response_model=CallRead)
async def post_decline_call(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead:
    return await service.decline_call(db, call_id, user)


@router.post("/{call_id}/cancel", response_model=CallRead)
async def post_cancel_call(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead:
    return await service.cancel_call(db, call_id, user)


@router.post("/{call_id}/end", response_model=CallRead)
async def post_end_call(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallRead:
    return await service.end_call(db, call_id, user)


@router.post("/{call_id}/token", response_model=CallTokenResponse)
async def post_call_token(
    call_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> CallTokenResponse:
    return await service.issue_call_token(db, call_id, user)


@ws_router.websocket("/calls")
async def calls_socket(
    websocket: WebSocket,
    db: AsyncSession = Depends(get_session),
) -> None:
    offered_protocols = websocket.scope.get("subprotocols", [])
    accepted_protocol = "togetherai.v1" if "togetherai.v1" in offered_protocols else None
    auth_subprotocol = next(
        (
            protocol.removeprefix("bearer.")
            for protocol in offered_protocols
            if protocol.startswith("bearer.")
        ),
        None,
    )
    if not auth_subprotocol:
        await websocket.accept(subprotocol=accepted_protocol)
        await websocket.close(code=4401, reason="Authentication required")
        return
    try:
        user_id = decode_access_token(auth_subprotocol)
    except ValueError:
        await websocket.accept(subprotocol=accepted_protocol)
        await websocket.close(code=4401, reason="Invalid access token")
        return
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        await websocket.accept(subprotocol=accepted_protocol)
        await websocket.close(code=4401, reason="Invalid access token")
        return

    await call_ws_manager.connect(user.id, websocket, subprotocol=accepted_protocol)
    active = await service.get_active_call(db, user)
    if active is not None:
        await call_ws_manager.emit_to_user(
            user.id, "call_state_updated", active.model_dump(mode="json")
        )
    try:
        while True:
            raw = await websocket.receive_json()
            if isinstance(raw, dict) and raw.get("event") == "heartbeat":
                await websocket.send_json({"event": "heartbeat", "payload": {"ok": True}})
    except WebSocketDisconnect:
        pass
    finally:
        call_ws_manager.disconnect(user.id, websocket)
