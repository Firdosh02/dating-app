from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_session
from app.core.security import decode_access_token
from app.modules.sessions import service
from app.modules.sessions.schemas import (
    ClientEvent,
    DareCompleteEvent,
    HeartbeatEvent,
    JoinSessionEvent,
    LeaveSessionEvent,
    NextQuestionEvent,
    PassPromptEvent,
    RequestSessionStateEvent,
    SelectTruthDareEvent,
    StartGameEvent,
    SubmitAnswerEvent,
    TruthResponseEvent,
)
from app.modules.users.models import User
from app.websocket.manager import manager

router = APIRouter()
event_adapter = TypeAdapter(ClientEvent)


async def _user_for_token(token: str, db: AsyncSession) -> User | None:
    try:
        user_id = decode_access_token(token)
    except ValueError:
        return None
    user = await db.get(User, user_id)
    return user if user is not None and user.is_active else None


@router.websocket("/sessions/{session_id}")
async def session_socket(
    websocket: WebSocket,
    session_id: UUID,
    db: AsyncSession = Depends(get_session),
) -> None:
    offered_protocols = websocket.scope.get("subprotocols", [])
    accepted_protocol = "togetherai.v1" if "togetherai.v1" in offered_protocols else None
    auth_subprotocol = next(
        (
            protocol.removeprefix("bearer.")
            for protocol in websocket.scope.get("subprotocols", [])
            if protocol.startswith("bearer.")
        ),
        None,
    )
    token = auth_subprotocol
    if not token:
        await websocket.accept(subprotocol=accepted_protocol)
        await websocket.close(code=4401, reason="Authentication required")
        return
    user = await _user_for_token(token, db)
    if user is None:
        await websocket.accept(subprotocol=accepted_protocol)
        await websocket.close(code=4401, reason="Invalid access token")
        return
    try:
        state, joined = await service.join(db, session_id, user)
    except HTTPException as exc:
        if exc.status_code in {403, 404, 409}:
            await websocket.accept(subprotocol=accepted_protocol)
            await websocket.close(code=4403, reason="Session access denied")
            return
        raise

    first_connection, reconnected = await manager.connect(
        session_id, user.id, websocket, subprotocol=accepted_protocol
    )
    await manager.send_user(
        session_id, user.id, "session_joined", {"user_id": str(user.id), "joined": joined}
    )
    await manager.send_user(session_id, user.id, "session_state", state.model_dump(mode="json"))
    for partner_id in manager.connected_users(session_id) - {user.id}:
        await manager.send_user(
            session_id, user.id, "partner_joined", {"user_id": str(partner_id)}
        )
    if first_connection:
        await manager.broadcast(
            session_id,
            "partner_reconnected" if reconnected else "partner_joined",
            {"user_id": str(user.id)},
            exclude=user.id,
        )
    try:
        while True:
            raw_event = await websocket.receive_json()
            try:
                event = event_adapter.validate_python(raw_event)
            except ValidationError as exc:
                await manager.send_user(
                    session_id,
                    user.id,
                    "error",
                    {"detail": "Invalid event", "issues": exc.errors()},
                )
                continue
            if await _handle_event(db, session_id, user, event):
                break
    except WebSocketDisconnect:
        pass
    finally:
        disconnected = manager.disconnect(session_id, user.id, websocket)
        if disconnected:
            await manager.broadcast(
                session_id, "partner_disconnected", {"user_id": str(user.id)}, exclude=user.id
            )
            await service.record_partner_disconnected(db, session_id, user.id)


async def _handle_event(
    db: AsyncSession, session_id: UUID, user: User, event: ClientEvent
) -> bool:
    if isinstance(event, LeaveSessionEvent):
        await manager.send_user(session_id, user.id, "session_state", {"left": True})
        return True
    try:
        if isinstance(event, (JoinSessionEvent, RequestSessionStateEvent)):
            if isinstance(event, JoinSessionEvent):
                await service.join(db, session_id, user)
            state = await service.get_state(db, session_id, user)
            await manager.send_user(session_id, user.id, "session_state", state.model_dump(mode="json"))
        elif isinstance(event, StartGameEvent):
            state, _, started = await service.ready(db, session_id, user)
            await manager.broadcast(
                session_id,
                "game_started" if started else "session_state",
                state.model_dump(mode="json"),
            )
        elif isinstance(event, SubmitAnswerEvent):
            state = await service.submit_answer(
                db, session_id, user, event.question_id, event.answer
            )
            await manager.send_user(session_id, user.id, "answer_submitted", {})
            await manager.broadcast(
                session_id,
                "progress_updated",
                {
                    "current_position": state.current_position,
                    "own_answer_submitted": state.own_answer_submitted,
                    "partner_answer_submitted": state.partner_answer_submitted,
                },
            )
            await manager.broadcast(
                session_id, "partner_answered", {"user_id": str(user.id)}, exclude=user.id
            )
            if state.revealed_answers is not None:
                await manager.broadcast(
                    session_id, "answers_revealed", {"answers": state.revealed_answers}
                )
        elif isinstance(event, SelectTruthDareEvent):
            state = await service.truth_or_dare_select(db, session_id, user, event.choice)
            await manager.send_user(
                session_id, user.id, "prompt_revealed",
                {"choice": event.choice, "prompt": state.current_question.content.get("prompt") if state.current_question else None},
            )
            await manager.broadcast(
                session_id, "truth_or_dare_selected", {"user_id": str(user.id)}, exclude=user.id
            )
        elif isinstance(event, TruthResponseEvent):
            state = await service.truth_or_dare_finish(
                db, session_id, user, action="truth_response", response=event.response
            )
            await manager.send_user(session_id, user.id, "answer_submitted", {})
            await manager.broadcast(session_id, "waiting_for_partner", {"current_position": state.current_position})
        elif isinstance(event, DareCompleteEvent):
            state = await service.truth_or_dare_finish(db, session_id, user, action="dare_complete")
            await manager.send_user(session_id, user.id, "answer_submitted", {})
            await manager.broadcast(session_id, "waiting_for_partner", {"current_position": state.current_position})
        elif isinstance(event, PassPromptEvent):
            state = await service.truth_or_dare_finish(
                db, session_id, user, action="pass", reason=event.reason
            )
            await manager.send_user(session_id, user.id, "answer_submitted", {"passed": True})
            await manager.broadcast(session_id, "waiting_for_partner", {"current_position": state.current_position})
        elif isinstance(event, NextQuestionEvent):
            state = await service.next_question(db, session_id, user)
            if state.status == "completed":
                await manager.broadcast(session_id, "score_updated", state.results or {})
            event_name = "game_completed" if state.status == "completed" else "question_changed"
            await manager.broadcast(session_id, event_name, state.model_dump(mode="json"))
        elif isinstance(event, HeartbeatEvent):
            await manager.send_user(session_id, user.id, "heartbeat", {"ok": True})
    except HTTPException as exc:
        await manager.send_user(session_id, user.id, "error", {"detail": exc.detail})
    return False
