from datetime import date
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.generator import generate_game
from app.ai.personalization import build_context
from app.ai.schemas import GeneratedGame
from app.modules.analytics.models import AnalyticsEventType
from app.modules.analytics.service import record_event
from app.modules.couples.models import CoupleMember
from app.modules.games.models import Game, GameQuestion
from app.modules.users.models import User


async def _require_member(session: AsyncSession, user: User, couple_id: UUID) -> None:
    member = await session.scalar(select(CoupleMember.id).where(
        CoupleMember.couple_id == couple_id, CoupleMember.user_id == user.id, CoupleMember.is_active.is_(True)
    ))
    if member is None:
        raise HTTPException(status_code=403, detail="User is not an active member of this couple")


async def _load_game(session: AsyncSession, game_id: UUID) -> Game:
    game = await session.scalar(select(Game).options(selectinload(Game.questions)).where(Game.id == game_id))
    if game is None:
        raise HTTPException(status_code=404, detail="Game not found")
    return game


async def get_daily(session: AsyncSession, user: User, couple_id: UUID, day: date) -> Game:
    await _require_member(session, user, couple_id)
    game = await session.scalar(select(Game.id).where(
        Game.couple_id == couple_id, Game.game_date == day, Game.generation_type == "daily"
    ))
    if game is None:
        raise HTTPException(status_code=404, detail="No daily game has been generated")
    return await _load_game(session, game)


async def generate_daily(session: AsyncSession, user: User, couple_id: UUID, day: date) -> Game:
    await _require_member(session, user, couple_id)
    existing = await session.scalar(select(Game.id).where(
        Game.couple_id == couple_id, Game.game_date == day, Game.generation_type == "daily"
    ))
    if existing:
        return await _load_game(session, existing)
    context = await build_context(session, couple_id)
    generated, provider = await generate_game(context)
    return await _persist_game(
        session, couple_id, day, generated, provider, context,
        user_id=user.id, generation_type="daily", game_type=generated.category
    )


async def active_couple_id(session: AsyncSession, user: User) -> UUID:
    couple_id = await session.scalar(select(CoupleMember.couple_id).where(
        CoupleMember.user_id == user.id, CoupleMember.is_active.is_(True)
    ))
    if couple_id is None:
        raise HTTPException(status_code=404, detail="Active couple membership required")
    return couple_id


async def generate_on_demand(
    session: AsyncSession, user: User, game_type: str, idempotency_key: str
) -> Game:
    couple_id = await active_couple_id(session, user)
    await _require_member(session, user, couple_id)
    existing = await session.scalar(select(Game.id).where(
        Game.couple_id == couple_id, Game.idempotency_key == idempotency_key
    ))
    if existing:
        existing_game = await _load_game(session, existing)
        if existing_game.game_type != game_type:
            raise HTTPException(status_code=409, detail="Idempotency-Key was already used for another game type")
        return existing_game
    context = await build_context(session, couple_id)
    generated, provider = await generate_game(context, game_type=game_type)
    if generated.category != game_type:
        raise HTTPException(status_code=502, detail="Game provider returned the wrong game type")
    return await _persist_game(
        session, couple_id, None, generated, provider, context,
        user_id=user.id, generation_type="on_demand", game_type=game_type,
        idempotency_key=idempotency_key,
    )


async def _persist_game(
    session: AsyncSession, couple_id: UUID, day: date | None, generated: GeneratedGame,
    provider: str, context, user_id: UUID | None = None, generation_type: str = "daily",
    game_type: str | None = None, idempotency_key: str | None = None,
) -> Game:
    game = Game(
        couple_id=couple_id, title=generated.title, description=generated.description,
        category=generated.category, game_date=day, status="ready",
        generation_type=generation_type, game_type=game_type or generated.category,
        generation_status="ready", idempotency_key=idempotency_key,
        estimated_duration=generated.estimated_duration,
        generation_metadata={"provider": provider, "shared_interests": list(context.shared_interests), "history_count": context.history_count},
        questions=[GameQuestion(
                   question_text=question.question_text,
                   question_type=question.question_type,
                   options=question.options,
                   content={
                       key: value for key, value in {
                           "truth_prompt": question.truth_prompt,
                           "dare_prompt": question.dare_prompt,
                       }.items() if value is not None
                   },
                   position=index,
               )
                   for index, question in enumerate(generated.questions, 1)],
    )
    session.add(game)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        lookup = select(Game.id).where(Game.couple_id == couple_id)
        if generation_type == "daily":
            lookup = lookup.where(Game.game_date == day, Game.generation_type == "daily")
        else:
            lookup = lookup.where(Game.idempotency_key == idempotency_key)
        existing = await session.scalar(lookup)
        if existing is None:
            raise
        existing_game = await _load_game(session, existing)
        if generation_type == "on_demand" and existing_game.game_type != game_type:
            raise HTTPException(status_code=409, detail="Idempotency-Key was already used for another game type")
        return existing_game
    game_id = game.id
    await record_event(
        session,
        event_type=AnalyticsEventType.GAME_GENERATED,
        couple_id=couple_id,
        user_id=user_id,
        game_id=game_id,
        metadata={
            "category": generated.category,
            "provider": provider,
            "question_count": len(generated.questions),
            "estimated_duration": generated.estimated_duration,
            "generation_type": generation_type,
            "game_type": game_type or generated.category,
        },
        idempotency_key=f"game_generated:{game_id}",
    )
    return await _load_game(session, game_id)


async def get_game(session: AsyncSession, user: User, game_id: UUID) -> Game:
    game = await _load_game(session, game_id)
    await _require_member(session, user, game.couple_id)
    return game


async def history(session: AsyncSession, user: User, couple_id: UUID, limit: int, offset: int) -> list[Game]:
    await _require_member(session, user, couple_id)
    return list((await session.scalars(select(Game).options(selectinload(Game.questions)).where(
        Game.couple_id == couple_id
    ).order_by(Game.created_at.desc()).limit(limit).offset(offset))).all())


async def list_games(session: AsyncSession, user: User, limit: int, offset: int) -> list[Game]:
    couple_id = await active_couple_id(session, user)
    return await history(session, user, couple_id, limit, offset)
