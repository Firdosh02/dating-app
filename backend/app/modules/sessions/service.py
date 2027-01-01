from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.analytics.models import AnalyticsEventType
from app.modules.analytics.service import record_event, stage_event
from app.modules.couples.models import CoupleMember
from app.modules.games.models import Game, GameQuestion
from app.modules.sessions.models import Answer, GameSession, SessionParticipant
from app.modules.sessions.schemas import SessionRead
from app.modules.users.models import User


def _http(code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


async def _active_member(session: AsyncSession, user_id: UUID, couple_id: UUID) -> bool:
    return bool(
        await session.scalar(
            select(CoupleMember.id).where(
                CoupleMember.user_id == user_id,
                CoupleMember.couple_id == couple_id,
                CoupleMember.is_active.is_(True),
            )
        )
    )


async def _get_session(session: AsyncSession, session_id: UUID, lock: bool = False) -> GameSession:
    statement = (
        select(GameSession)
        .execution_options(populate_existing=True)
        .options(
            selectinload(GameSession.participants),
            selectinload(GameSession.answers),
        )
        .where(GameSession.id == session_id)
    )
    if lock:
        statement = statement.with_for_update()
    game_session = await session.scalar(statement)
    if game_session is None:
        raise _http(status.HTTP_404_NOT_FOUND, "Session not found")
    return game_session


async def _authorized_session(
    db: AsyncSession, session_id: UUID, user: User, lock: bool = False
) -> GameSession:
    game_session = await _get_session(db, session_id, lock)
    if not await _active_member(db, user.id, game_session.couple_id):
        raise _http(status.HTTP_403_FORBIDDEN, "User is not an active member of this couple")
    return game_session


async def _ensure_participant(db: AsyncSession, game_session: GameSession, user: User) -> bool:
    participant = await db.scalar(
        select(SessionParticipant).where(
            SessionParticipant.session_id == game_session.id,
            SessionParticipant.user_id == user.id,
        )
    )
    if participant:
        return False
    count = await db.scalar(
        select(func.count()).select_from(SessionParticipant).where(
            SessionParticipant.session_id == game_session.id
        )
    )
    if count >= 2:
        raise _http(status.HTTP_409_CONFLICT, "Session already has two participants")
    db.add(SessionParticipant(session_id=game_session.id, user_id=user.id, joined_order=int(count or 0) + 1))
    return True


async def _record_event(
    db: AsyncSession,
    game_session: GameSession,
    user_id: UUID,
    event_type: str,
    metadata: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> None:
    await stage_event(
        db,
        couple_id=game_session.couple_id,
        user_id=user_id,
        game_id=game_session.game_id,
        session_id=game_session.id,
        event_type=event_type,
        metadata=metadata,
        idempotency_key=idempotency_key,
    )


def _session_duration_seconds(game_session: GameSession) -> float | None:
    if game_session.started_at is None or game_session.completed_at is None:
        return None
    started = (
        game_session.started_at.replace(tzinfo=UTC)
        if game_session.started_at.tzinfo is None
        else game_session.started_at
    )
    completed = (
        game_session.completed_at.replace(tzinfo=UTC)
        if game_session.completed_at.tzinfo is None
        else game_session.completed_at
    )
    delta = (completed - started).total_seconds()
    return round(delta, 2) if delta >= 0 else None


async def list_active_sessions(db: AsyncSession, user: User) -> list[dict[str, Any]]:
    couple_id = await db.scalar(
        select(CoupleMember.couple_id).where(
            CoupleMember.user_id == user.id,
            CoupleMember.is_active.is_(True),
        )
    )
    if couple_id is None:
        return []
    rows = (
        await db.execute(
            select(GameSession, Game)
            .join(Game, Game.id == GameSession.game_id)
            .options(selectinload(GameSession.participants))
            .where(
                GameSession.couple_id == couple_id,
                GameSession.status.in_(("waiting", "active")),
            )
            .order_by(GameSession.created_at.desc())
        )
    ).all()
    summaries: list[dict[str, Any]] = []
    for game_session, game in rows:
        participant_ids = {p.user_id for p in game_session.participants}
        partner_waiting = (
            len(participant_ids) > 0 and user.id not in participant_ids
        )
        summaries.append(
            {
                "session_id": game_session.id,
                "game_id": game.id,
                "game_title": game.title,
                "game_type": game.game_type,
                "generation_type": game.generation_type,
                "status": game_session.status,
                "participant_count": len(participant_ids),
                "partner_waiting": partner_waiting,
                "room_code": str(game_session.id)[:8].upper(),
            }
        )
    return summaries


async def create_or_get(db: AsyncSession, game_id: UUID, user: User) -> GameSession:
    game = await db.scalar(select(Game).where(Game.id == game_id))
    if game is None:
        raise _http(status.HTTP_404_NOT_FOUND, "Game not found")
    if not await _active_member(db, user.id, game.couple_id):
        raise _http(status.HTTP_403_FORBIDDEN, "User is not an active member of this couple")
    couple_id = game.couple_id
    existing = await db.scalar(
        select(GameSession).where(
            GameSession.game_id == game_id,
            GameSession.couple_id == couple_id,
            GameSession.status.in_({"waiting", "active"}),
        )
    )
    if existing:
        joined = await _ensure_participant(db, existing, user)
        if joined:
            await _record_event(db, existing, user.id, "session_joined")
        await db.commit()
        return await _get_session(db, existing.id)
    game_session = GameSession(game_id=game_id, couple_id=couple_id, status="waiting")
    db.add(game_session)
    try:
        await db.flush()
        db.add(SessionParticipant(session_id=game_session.id, user_id=user.id, joined_order=1))
        await _record_event(db, game_session, user.id, "session_created")
        await db.commit()
    except IntegrityError:
        await db.rollback()
        await db.refresh(user)
        existing = await db.scalar(
            select(GameSession).where(
                GameSession.game_id == game_id,
                GameSession.couple_id == couple_id,
                GameSession.status.in_({"waiting", "active"}),
            )
        )
        if existing is None:
            raise
        await _ensure_participant(db, existing, user)
        await db.commit()
        return await _get_session(db, existing.id)
    return await _get_session(db, game_session.id)


async def get_state(db: AsyncSession, session_id: UUID, user: User) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user)
    game = await db.scalar(
        select(Game).options(selectinload(Game.questions)).where(Game.id == game_session.game_id)
    )
    if game is None:
        raise _http(status.HTTP_404_NOT_FOUND, "Game not found")
    current = next(
        (question for question in game.questions if question.position == game_session.current_position), None
    )
    ordered_participants = sorted(game_session.participants, key=lambda item: item.joined_order)
    participants: list[dict[str, Any]] = []
    for participant in ordered_participants:
        member_user = await db.get(User, participant.user_id)
        if member_user:
            participants.append(
                {
                    "user_id": str(participant.user_id),
                    "display_name": member_user.display_name,
                    "ready": participant.ready_at is not None,
                }
            )
    question_answers = [
        answer for answer in game_session.answers
        if current is not None and answer.question_id == current.id
    ]
    own = next((answer for answer in question_answers if answer.user_id == user.id), None)
    partner = next((answer for answer in question_answers if answer.user_id != user.id), None)
    reveal = None
    if own and partner and game.game_type != "truth_or_dare" or game_session.status == "completed" and game.game_type == "truth_or_dare":
        reveal = [
            {"user_id": str(answer.user_id), "answer": answer.answer}
            for answer in question_answers
        ]
    expected_action = "answer"
    question_content: dict[str, Any] = {}
    if current and game.game_type == "guess_your_partner" and len(ordered_participants) == 2:
        predictor_id = ordered_participants[(current.position - 1) % 2].user_id
        expected_action = "prediction" if user.id == predictor_id else "actual_answer"
    elif current and game.game_type == "truth_or_dare" and len(ordered_participants) == 2:
        turn_owner = ordered_participants[(current.position - 1) % 2].user_id
        expected_action = "truth_or_dare" if user.id == turn_owner else "waiting_turn"
        if own and own.answer.get("prompt"):
            question_content = {"selected": own.answer.get("choice"), "prompt": own.answer["prompt"]}
    return SessionRead(
        id=game_session.id,
        game_id=game_session.game_id,
        couple_id=game_session.couple_id,
        status=game_session.status,
        current_position=game_session.current_position,
        question_count=len(game.questions),
        game_type=game.game_type,
        expected_action=expected_action,
        started_at=game_session.started_at,
        completed_at=game_session.completed_at,
        participants=participants,
        current_question=(
            {
                "id": current.id,
                "question_text": current.question_text,
                "question_type": current.question_type,
                "options": current.options,
                "position": current.position,
                "content": question_content,
            }
            if current else None
        ),
        own_answer_submitted=own is not None,
        partner_answer_submitted=partner is not None,
        revealed_answers=reveal,
        results=game_session.results if game_session.status == "completed" else None,
    )


async def join(db: AsyncSession, session_id: UUID, user: User) -> tuple[SessionRead, bool]:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status in {"completed", "abandoned"}:
        raise _http(status.HTTP_409_CONFLICT, "Session is no longer accepting participants")
    joined = await _ensure_participant(db, game_session, user)
    if joined:
        await _record_event(db, game_session, user.id, "session_joined")
    await db.commit()
    return await get_state(db, session_id, user), joined


async def ready(db: AsyncSession, session_id: UUID, user: User) -> tuple[SessionRead, bool, bool]:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status in {"completed", "abandoned"}:
        raise _http(status.HTTP_409_CONFLICT, "Session cannot be started")
    await _ensure_participant(db, game_session, user)
    participant = await db.scalar(
        select(SessionParticipant).where(
            SessionParticipant.session_id == session_id, SessionParticipant.user_id == user.id
        )
    )
    if participant and participant.ready_at is None:
        participant.ready_at = datetime.now(UTC)
    await db.flush()
    ready_count = await db.scalar(
        select(func.count()).select_from(SessionParticipant).where(
            SessionParticipant.session_id == session_id, SessionParticipant.ready_at.is_not(None)
        )
    )
    started = False
    if ready_count == 2 and game_session.status == "waiting":
        game_session.status = "active"
        game_session.started_at = datetime.now(UTC)
        await _record_event(
            db,
            game_session,
            user.id,
            AnalyticsEventType.GAME_STARTED,
            idempotency_key=f"game_started:{game_session.id}",
        )
        started = True
    await db.commit()
    return await get_state(db, session_id, user), True, started


async def submit_answer(
    db: AsyncSession, session_id: UUID, user: User, question_id: UUID, value: dict[str, Any]
) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status != "active":
        raise _http(status.HTTP_409_CONFLICT, "Session is not active")
    participant_ids = {participant.user_id for participant in game_session.participants}
    if user.id not in participant_ids:
        raise _http(status.HTTP_403_FORBIDDEN, "Join the session before answering")
    question = await db.scalar(
        select(GameQuestion).where(
            GameQuestion.id == question_id, GameQuestion.game_id == game_session.game_id
        )
    )
    if question is None:
        raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "Question does not belong to this game")
    if question.position != game_session.current_position:
        raise _http(status.HTTP_409_CONFLICT, "Answers must be submitted for the current question")
    game = await db.scalar(select(Game).where(Game.id == game_session.game_id))
    if game is None:
        raise _http(status.HTTP_404_NOT_FOUND, "Game not found")
    participants = sorted(game_session.participants, key=lambda item: item.joined_order)
    if game.game_type == "truth_or_dare":
        raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "Use the Truth or Dare action endpoints")
    answer_value = value.get("value")
    if game.game_type == "guess_your_partner":
        if len(participants) != 2:
            raise _http(status.HTTP_409_CONFLICT, "Both partners must join before Guess Your Partner")
        role = value.get("kind")
        predictor_id = participants[(question.position - 1) % 2].user_id
        expected_role = "prediction" if user.id == predictor_id else "actual"
        if role != expected_role:
            raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, f"This turn requires a {expected_role}")
        if not isinstance(answer_value, str) or answer_value not in question.options:
            raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "Answer must match one of the question options")
        answer_payload = {"kind": role, "value": answer_value}
    else:
        if not isinstance(answer_value, str) or not answer_value.strip() or len(answer_value) > 2000:
            raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "Answer must contain a non-empty value up to 2000 characters")
        if answer_value not in question.options:
            raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "Answer must match one of the question options")
        answer_payload = {"value": answer_value.strip()}
    db.add(Answer(session_id=session_id, question_id=question_id, user_id=user.id, answer=answer_payload))
    await _record_event(
        db,
        game_session,
        user.id,
        AnalyticsEventType.QUESTION_ANSWERED,
        {
            "question_position": question.position,
            "question_type": question.question_type,
        },
        idempotency_key=f"question_answered:{session_id}:{question_id}:{user.id}",
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise _http(status.HTTP_409_CONFLICT, "An answer was already submitted for this question") from None
    return await get_state(db, session_id, user)


async def truth_or_dare_select(
    db: AsyncSession, session_id: UUID, user: User, choice: str
) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status != "active":
        raise _http(status.HTTP_409_CONFLICT, "Session is not active")
    game = await db.scalar(select(Game).where(Game.id == game_session.game_id))
    question = await db.scalar(select(GameQuestion).where(
        GameQuestion.game_id == game_session.game_id,
        GameQuestion.position == game_session.current_position,
    ))
    if game is None or game.game_type != "truth_or_dare" or question is None:
        raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "This session is not on a Truth or Dare prompt")
    participants = sorted(game_session.participants, key=lambda item: item.joined_order)
    if len(participants) != 2 or participants[(question.position - 1) % 2].user_id != user.id:
        raise _http(status.HTTP_403_FORBIDDEN, "It is your partner's turn")
    existing = await db.scalar(select(Answer).where(
        Answer.session_id == session_id, Answer.question_id == question.id, Answer.user_id == user.id
    ))
    if existing:
        raise _http(status.HTTP_409_CONFLICT, "This turn has already been submitted")
    prompt = question.content.get(f"{choice}_prompt")
    if choice not in {"truth", "dare"} or not isinstance(prompt, str) or not prompt:
        raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "The selected prompt is unavailable")
    db.add(Answer(
        session_id=session_id, question_id=question.id, user_id=user.id,
        answer={"kind": "selected", "choice": choice, "prompt": prompt},
    ))
    await _record_event(db, game_session, user.id, "truth_or_dare_selected", {"choice": choice})
    await db.commit()
    return await get_state(db, session_id, user)


async def truth_or_dare_finish(
    db: AsyncSession, session_id: UUID, user: User, *, action: str,
    response: str | None = None, reason: str | None = None,
) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status != "active":
        raise _http(status.HTTP_409_CONFLICT, "Session is not active")
    game = await db.scalar(select(Game).where(Game.id == game_session.game_id))
    question = await db.scalar(select(GameQuestion).where(
        GameQuestion.game_id == game_session.game_id,
        GameQuestion.position == game_session.current_position,
    ))
    if game is None or game.game_type != "truth_or_dare" or question is None:
        raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "This session is not on a Truth or Dare prompt")
    participants = sorted(game_session.participants, key=lambda item: item.joined_order)
    if len(participants) != 2 or participants[(question.position - 1) % 2].user_id != user.id:
        raise _http(status.HTTP_403_FORBIDDEN, "It is your partner's turn")
    answer = await db.scalar(select(Answer).where(
        Answer.session_id == session_id, Answer.question_id == question.id, Answer.user_id == user.id
    ))
    if action in {"truth_response", "dare_complete"}:
        expected_choice = "truth" if action == "truth_response" else "dare"
        if answer is None or answer.answer.get("kind") != "selected" or answer.answer.get("choice") != expected_choice:
            raise _http(status.HTTP_409_CONFLICT, f"Select {expected_choice} before submitting this action")
        if action == "truth_response":
            if not response or not response.strip() or len(response) > 2000:
                raise _http(status.HTTP_422_UNPROCESSABLE_ENTITY, "Truth response must contain 1 to 2000 characters")
            answer.answer = {"kind": "truth", "prompt": answer.answer["prompt"], "response": response.strip()}
        else:
            answer.answer = {"kind": "dare", "prompt": answer.answer["prompt"], "completed": True}
    elif action == "pass":
        if answer is not None:
            raise _http(status.HTTP_409_CONFLICT, "This turn has already been submitted")
        answer = Answer(
            session_id=session_id, question_id=question.id, user_id=user.id,
            answer={"kind": "pass", "reason": reason.strip() if reason else None},
        )
        db.add(answer)
    await _record_event(db, game_session, user.id, "truth_or_dare_turn_submitted", {"action": action})
    await db.commit()
    return await get_state(db, session_id, user)


async def next_question(db: AsyncSession, session_id: UUID, user: User) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status != "active":
        raise _http(status.HTTP_409_CONFLICT, "Session is not active")
    game = await db.scalar(
        select(Game).options(selectinload(Game.questions)).where(Game.id == game_session.game_id)
    )
    if game is None:
        raise _http(status.HTTP_404_NOT_FOUND, "Game not found")
    current = next((q for q in game.questions if q.position == game_session.current_position), None)
    if current is None:
        raise _http(status.HTTP_409_CONFLICT, "Current question is unavailable")
    game = await db.scalar(select(Game).where(Game.id == game_session.game_id))
    if game is None:
        raise _http(status.HTTP_404_NOT_FOUND, "Game not found")
    participant_ids = [participant.user_id for participant in game_session.participants]
    submitted_answers = list((await db.scalars(select(Answer).where(
        Answer.session_id == session_id, Answer.question_id == current.id,
        Answer.user_id.in_(participant_ids),
    ))).all())
    if game.game_type == "truth_or_dare":
        ordered = sorted(game_session.participants, key=lambda item: item.joined_order)
        turn_owner_id = ordered[(current.position - 1) % 2].user_id
        turn = next((item for item in submitted_answers if item.user_id == turn_owner_id), None)
        if turn is None or turn.answer.get("kind") == "selected":
            raise _http(status.HTTP_409_CONFLICT, "Complete or pass the selected Truth or Dare prompt first")
    elif len(submitted_answers) != 2:
        raise _http(status.HTTP_409_CONFLICT, "Both partners must answer before progressing")
    next_position = game_session.current_position + 1
    if next_position > len(game.questions):
        game_session.status = "completed"
        game_session.completed_at = datetime.now(UTC)
        game_session.results = await _calculate_results(db, game_session, game)
        duration = _session_duration_seconds(game_session)
        await _record_event(
            db,
            game_session,
            user.id,
            AnalyticsEventType.GAME_COMPLETED,
            {"duration_seconds": duration} if duration is not None else {},
            idempotency_key=f"game_completed:{game_session.id}",
        )
        if duration is not None:
            await _record_event(
                db,
                game_session,
                user.id,
                AnalyticsEventType.SESSION_DURATION,
                {"duration_seconds": duration},
                idempotency_key=f"session_duration:{game_session.id}",
            )
    else:
        game_session.current_position = next_position
        await _record_event(db, game_session, user.id, "question_changed", {"position": next_position})
    await db.commit()
    return await get_state(db, session_id, user)


async def complete(db: AsyncSession, session_id: UUID, user: User) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status == "completed":
        return await get_state(db, session_id, user)
    if game_session.status != "active":
        raise _http(status.HTTP_409_CONFLICT, "Session is not active")
    game = await db.scalar(
        select(Game).options(selectinload(Game.questions)).where(Game.id == game_session.game_id)
    )
    if game is None or game_session.current_position != len(game.questions):
        raise _http(status.HTTP_409_CONFLICT, "All questions must be completed before finishing")
    question = next(
        (item for item in game.questions if item.position == game_session.current_position), None
    )
    if question is None:
        raise _http(status.HTTP_409_CONFLICT, "Current question is unavailable")
    participant_ids = [participant.user_id for participant in game_session.participants]
    answers = list((await db.scalars(select(Answer).where(
        Answer.session_id == session_id,
        Answer.question_id == question.id,
        Answer.user_id.in_(participant_ids),
    ))).all())
    if game.game_type == "truth_or_dare":
        ordered = sorted(game_session.participants, key=lambda item: item.joined_order)
        owner_id = ordered[(question.position - 1) % 2].user_id
        turn = next((item for item in answers if item.user_id == owner_id), None)
        if turn is None or turn.answer.get("kind") == "selected":
            raise _http(status.HTTP_409_CONFLICT, "Complete or pass the selected Truth or Dare prompt first")
    elif len(answers) != 2:
        raise _http(status.HTTP_409_CONFLICT, "Both partners must answer before finishing")
    game_session.status = "completed"
    game_session.completed_at = datetime.now(UTC)
    game_session.results = await _calculate_results(db, game_session, game)
    duration = _session_duration_seconds(game_session)
    await _record_event(
        db,
        game_session,
        user.id,
        AnalyticsEventType.GAME_COMPLETED,
        {"duration_seconds": duration} if duration is not None else {},
        idempotency_key=f"game_completed:{game_session.id}",
    )
    if duration is not None:
        await _record_event(
            db,
            game_session,
            user.id,
            AnalyticsEventType.SESSION_DURATION,
            {"duration_seconds": duration},
            idempotency_key=f"session_duration:{game_session.id}",
        )
    await db.commit()
    return await get_state(db, session_id, user)


async def _calculate_results(
    db: AsyncSession, game_session: GameSession, game: Game
) -> dict[str, Any]:
    answers = list((await db.scalars(select(Answer).where(
        Answer.session_id == game_session.id
    ))).all())
    by_question: dict[UUID, list[Answer]] = {}
    for answer in answers:
        by_question.setdefault(answer.question_id, []).append(answer)
    questions = list((await db.scalars(select(GameQuestion).where(
        GameQuestion.game_id == game.id
    ).order_by(GameQuestion.position))).all())
    if game.game_type == "truth_or_dare":
        done = sum(answer.answer.get("kind") in {"truth", "dare"} for answer in answers)
        passed = sum(answer.answer.get("kind") == "pass" for answer in answers)
        return {"completed_prompts": done, "passed_prompts": passed, "participating_turns": done + passed}
    if game.game_type == "guess_your_partner":
        ordered = sorted(game_session.participants, key=lambda item: item.joined_order)
        correct_by_user = {str(participant.user_id): 0 for participant in ordered}
        evaluated = 0
        correct = 0
        for question in questions:
            records = by_question.get(question.id, [])
            prediction = next((row for row in records if row.answer.get("kind") == "prediction"), None)
            actual = next((row for row in records if row.answer.get("kind") == "actual"), None)
            if prediction and actual:
                evaluated += 1
                matched = prediction.answer.get("value", "").casefold() == actual.answer.get("value", "").casefold()
                if matched:
                    correct += 1
                    correct_by_user[str(prediction.user_id)] += 1
        return {
            "correct_predictions": correct,
            "total_predictions": evaluated,
            "prediction_accuracy_percent": round(100 * correct / evaluated, 1) if evaluated else 0.0,
            "total_score": correct,
            "per_user": [
                {"user_id": user_id, "correct_predictions": count,
                 "accuracy_percent": round(100 * count / max(1, sum(
                     row.user_id == UUID(user_id) and row.answer.get("kind") == "prediction" for row in answers
                 )), 1)}
                for user_id, count in correct_by_user.items()
            ],
        }
    compared = 0
    matches = 0
    for question in questions:
        records = by_question.get(question.id, [])
        if len(records) == 2:
            compared += 1
            values = [str(row.answer.get("value", "")).casefold() for row in records]
            matches += values[0] == values[1]
    return {
        "questions_compared": compared,
        "matching_answers": matches,
        "match_percentage": round(100 * matches / compared, 1) if compared else 0.0,
    }


async def abandon_session(db: AsyncSession, session_id: UUID, user: User) -> SessionRead:
    game_session = await _authorized_session(db, session_id, user, lock=True)
    if game_session.status == "completed":
        raise _http(status.HTTP_409_CONFLICT, "Completed sessions cannot be abandoned")
    if game_session.status != "abandoned":
        game_session.status = "abandoned"
        await _record_event(
            db,
            game_session,
            user.id,
            AnalyticsEventType.GAME_ABANDONED,
            idempotency_key=f"game_abandoned:{game_session.id}",
        )
        await db.commit()
    return await get_state(db, session_id, user)


async def record_partner_disconnected(
    db: AsyncSession, session_id: UUID, user_id: UUID
) -> None:
    try:
        game_session = await db.get(GameSession, session_id)
        if game_session is None:
            return
        participant = await db.scalar(select(SessionParticipant).where(
            SessionParticipant.session_id == session_id,
            SessionParticipant.user_id == user_id,
        ))
        if participant is not None:
            participant.last_disconnected_at = datetime.now(UTC)
            await db.commit()
        await record_event(
            db,
            event_type=AnalyticsEventType.PARTNER_DISCONNECTED,
            couple_id=game_session.couple_id,
            user_id=user_id,
            game_id=game_session.game_id,
            session_id=game_session.id,
            metadata={"session_status": game_session.status},
        )
    except Exception:
        import logging

        logging.getLogger(__name__).exception(
            "Failed to record partner_disconnected for session %s", session_id
        )


async def results(db: AsyncSession, session_id: UUID, user: User) -> dict[str, Any]:
    game_session = await _authorized_session(db, session_id, user)
    if game_session.status != "completed":
        raise _http(status.HTTP_409_CONFLICT, "Results are available after the session is completed")
    answers = await db.scalars(
        select(Answer).where(Answer.session_id == session_id).order_by(Answer.created_at, Answer.id)
    )
    state = await get_state(db, session_id, user)
    return {
        **state.model_dump(mode="json"),
        "answers": [
            {"question_id": str(answer.question_id), "user_id": str(answer.user_id), "answer": answer.answer}
            for answer in answers
        ],
        "results": game_session.results,
    }
