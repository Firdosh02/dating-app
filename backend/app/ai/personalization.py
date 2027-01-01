from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.couples.models import CoupleMember
from app.modules.games.models import Game
from app.modules.users.models import User, UserInterest

CATEGORIES = (
    "would_you_rather", "couple_trivia", "guess_your_partner", "truth_or_dare", "this_or_that"
)


@dataclass(frozen=True)
class PersonalizationContext:
    interest_slugs: tuple[str, ...]
    shared_interests: tuple[str, ...]
    category_scores: dict[str, float]
    recent_categories: tuple[str, ...]
    history_count: int
    recent_game_types: tuple[str, ...] = ()
    recent_questions: tuple[str, ...] = ()
    partner_interests: tuple[tuple[str, ...], tuple[str, ...]] = ((), ())


async def build_context(session: AsyncSession, couple_id: UUID) -> PersonalizationContext:
    members = list((await session.scalars(
        select(CoupleMember).options(
            selectinload(CoupleMember.user).selectinload(User.interests).selectinload(UserInterest.interest)
        ).where(CoupleMember.couple_id == couple_id, CoupleMember.is_active.is_(True))
    )).all())
    if len(members) != 2:
        raise ValueError("A personalized game requires exactly two active couple members")
    interest_sets = [
        {association.interest.slug for association in member.user.interests}
        for member in members
    ]
    combined = tuple(sorted(interest_sets[0] | interest_sets[1]))
    shared = tuple(sorted(interest_sets[0] & interest_sets[1]))
    history = list((await session.scalars(
        select(Game)
        .options(selectinload(Game.questions))
        .where(Game.couple_id == couple_id)
        .order_by(Game.created_at.desc())
        .limit(20)
    )).all())
    counts = Counter(game.category for game in history)
    base = {category: 1.0 for category in CATEGORIES}
    if shared:
        base["couple_trivia"] += 2.0
        base["guess_your_partner"] += 1.5
    if combined:
        base["would_you_rather"] += 1.0
        base["this_or_that"] += 1.0
        base["truth_or_dare"] += 0.5
    for category in CATEGORIES:
        base[category] -= min(counts[category] * 0.8, 3.0)
    return PersonalizationContext(
        interest_slugs=combined,
        shared_interests=shared,
        category_scores=base,
        recent_categories=tuple(game.category for game in history[:5]),
        history_count=len(history),
        recent_game_types=tuple(game.game_type for game in history[:10]),
        recent_questions=tuple(
            question.question_text
            for game in history[:4]
            for question in game.questions[:3]
        ),
        partner_interests=(tuple(sorted(interest_sets[0])), tuple(sorted(interest_sets[1]))),
    )


def preferred_categories(context: PersonalizationContext) -> list[str]:
    return sorted(CATEGORIES, key=lambda category: (-context.category_scores.get(category, 1.0), category))
