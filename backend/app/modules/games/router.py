from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_session
from app.modules.games.models import Game
from app.modules.games.schemas import (
    CoupleIdRequest,
    GameGenerateRequest,
    GameRead,
    GameTypeRead,
)
from app.modules.games.service import (
    active_couple_id,
    generate_daily,
    generate_on_demand,
    get_daily,
    get_game,
    history,
    list_games,
)
from app.modules.users.models import User

router = APIRouter(prefix="/games", tags=["games"])


def serialize(game: Game) -> GameRead:
    return GameRead(id=str(game.id), title=game.title, description=game.description, category=game.category,
                    game_date=game.game_date.isoformat() if game.game_date else None,
                    generation_type=game.generation_type, game_type=game.game_type,
                    generation_status=game.generation_status, status=game.status,
                    estimated_duration=game.estimated_duration, generation_metadata=game.generation_metadata,
                    questions=[{"id": str(question.id), "question_text": question.question_text,
                                "question_type": question.question_type, "options": question.options,
                                "position": question.position, "content": {}}
                               for question in game.questions])


@router.post("/generate", response_model=GameRead, status_code=status.HTTP_201_CREATED)
async def post_generate(
    payload: GameGenerateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", min_length=8, max_length=255),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> GameRead:
    if payload.game_type is None:
        assert payload.couple_id is not None
        return serialize(await generate_daily(session, user, payload.couple_id, date.today()))
    if not idempotency_key:
        raise HTTPException(status_code=422, detail="Idempotency-Key header is required for on-demand generation")
    return serialize(await generate_on_demand(session, user, payload.game_type, idempotency_key))


@router.post("/generate/daily", response_model=GameRead, status_code=status.HTTP_201_CREATED)
async def post_generate_daily(
    payload: CoupleIdRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> GameRead:
    return serialize(await generate_daily(session, user, payload.couple_id, date.today()))


@router.get("/types", response_model=list[GameTypeRead])
async def game_types(user: User = Depends(get_current_user)) -> list[GameTypeRead]:
    return [
        GameTypeRead(game_type="couple_trivia", name="Couple Trivia", mechanics="Both answer the same question; answers reveal together."),
        GameTypeRead(game_type="would_you_rather", name="Would You Rather", mechanics="Both choose between two scenarios; compare choices."),
        GameTypeRead(game_type="this_or_that", name="This or That", mechanics="Both choose between two preferences; compare matches."),
        GameTypeRead(game_type="guess_your_partner", name="Guess Your Partner", mechanics="Partners alternate prediction and actual answer roles."),
        GameTypeRead(game_type="truth_or_dare", name="Truth or Dare", mechanics="Partners alternate turns, choose a safe prompt, respond, complete, or pass."),
    ]


@router.get("", response_model=list[GameRead])
async def get_games(
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session),
) -> list[GameRead]:
    return [serialize(game) for game in await list_games(session, user, limit, offset)]


@router.get("/daily", response_model=GameRead)
async def get_daily_game(
    couple_id: UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> GameRead:
    if couple_id is None:
        couple_id = await active_couple_id(session, user)
    return serialize(await get_daily(session, user, couple_id, date.today()))


@router.get("/history", response_model=list[GameRead])
async def get_history(
    couple_id: UUID | None = Query(default=None),
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session),
) -> list[GameRead]:
    if couple_id is None:
        couple_id = await active_couple_id(session, user)
    return [serialize(game) for game in await history(session, user, couple_id, limit, offset)]


@router.get("/{game_id}", response_model=GameRead)
async def get_game_detail(game_id: UUID, user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)) -> GameRead:
    return serialize(await get_game(session, user, game_id))
