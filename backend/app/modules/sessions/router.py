from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_session
from app.modules.sessions import service
from app.modules.sessions.schemas import (
    ActiveSessionSummary,
    AnswerSubmit,
    DareCompletion,
    JoinResponse,
    NextResponse,
    PassPrompt,
    SessionRead,
    SessionResult,
    StartResponse,
    TruthDareSelect,
    TruthResponse,
)
from app.modules.users.models import User

router = APIRouter(tags=["game sessions"])


@router.post("/games/{game_id}/sessions", response_model=SessionRead, status_code=status.HTTP_200_OK)
async def create_session(
    game_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> SessionRead:
    game_session = await service.create_or_get(db, game_id, user)
    return await service.get_state(db, game_session.id, user)


@router.get("/sessions/active", response_model=list[ActiveSessionSummary])
async def get_active_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> list[ActiveSessionSummary]:
    return [
        ActiveSessionSummary.model_validate(item)
        for item in await service.list_active_sessions(db, user)
    ]


@router.get("/sessions/{session_id}", response_model=SessionRead)
async def get_session_state(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.get_state(db, session_id, user)


@router.post("/sessions/{session_id}/join", response_model=JoinResponse)
async def join_session(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> JoinResponse:
    state, joined = await service.join(db, session_id, user)
    return JoinResponse(session=state, joined=joined)


@router.post("/sessions/{session_id}/start", response_model=StartResponse)
async def start_session(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> StartResponse:
    state, ready, started = await service.ready(db, session_id, user)
    return StartResponse(session=state, ready=ready, started=started)


@router.post("/sessions/{session_id}/answers", response_model=SessionRead)
async def post_answer(
    session_id: UUID,
    payload: AnswerSubmit,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.submit_answer(db, session_id, user, payload.question_id, payload.answer)


@router.post("/sessions/{session_id}/truth-or-dare/select", response_model=SessionRead)
async def select_truth_or_dare(
    session_id: UUID, payload: TruthDareSelect,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.truth_or_dare_select(db, session_id, user, payload.choice)


@router.post("/sessions/{session_id}/truth-or-dare/respond", response_model=SessionRead)
async def respond_truth(
    session_id: UUID, payload: TruthResponse,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.truth_or_dare_finish(
        db, session_id, user, action="truth_response", response=payload.response
    )


@router.post("/sessions/{session_id}/truth-or-dare/complete", response_model=SessionRead)
async def complete_dare(
    session_id: UUID, payload: DareCompletion,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.truth_or_dare_finish(db, session_id, user, action="dare_complete")


@router.post("/sessions/{session_id}/pass", response_model=SessionRead)
async def pass_prompt(
    session_id: UUID, payload: PassPrompt,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.truth_or_dare_finish(
        db, session_id, user, action="pass", reason=payload.reason
    )


@router.post("/sessions/{session_id}/next", response_model=NextResponse)
async def post_next(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> NextResponse:
    return NextResponse(session=await service.next_question(db, session_id, user))


@router.post("/sessions/{session_id}/complete", response_model=SessionRead)
async def post_complete(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.complete(db, session_id, user)


@router.post("/sessions/{session_id}/abandon", response_model=SessionRead)
async def post_abandon(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> SessionRead:
    return await service.abandon_session(db, session_id, user)


@router.get("/sessions/{session_id}/results", response_model=SessionResult)
async def get_results(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> SessionResult:
    return SessionResult.model_validate(await service.results(db, session_id, user))
