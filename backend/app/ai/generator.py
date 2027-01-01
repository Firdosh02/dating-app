import asyncio
import logging
import time

from openai import AsyncOpenAI, OpenAIError, RateLimitError
from pydantic import ValidationError

from app.ai.personalization import PersonalizationContext, preferred_categories
from app.ai.prompts import SYSTEM_PROMPT, build_user_prompt
from app.ai.schemas import GeneratedGame, GeneratedQuestion
from app.core.config import settings

logger = logging.getLogger(__name__)

_COOLDOWN_UNTIL_MONOTONIC: float = 0.0
_TRANSIENT_RATE_LIMIT_COOLDOWN_SECONDS = 60.0
_QUOTA_EXHAUSTED_COOLDOWN_SECONDS = 300.0
_MAX_RETRY_AFTER_SECONDS = 2.0


def reset_rate_limit_cooldown() -> None:
    """Clear the in-process OpenAI cooldown (useful for tests)."""
    global _COOLDOWN_UNTIL_MONOTONIC
    _COOLDOWN_UNTIL_MONOTONIC = 0.0


def _rate_limit_code(exc: RateLimitError) -> str | None:
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        return code
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict) and isinstance(err.get("code"), str):
            return err["code"]
    return None


def _is_quota_exhausted(exc: RateLimitError) -> bool:
    code = _rate_limit_code(exc)
    if code in {"insufficient_quota", "billing_hard_limit_reached"}:
        return True
    message = str(exc).lower()
    return "insufficient_quota" in message or "exceeded your current quota" in message


def _retry_delay_seconds(exc: RateLimitError) -> float:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        raw = headers.get("retry-after")
        if raw is not None:
            try:
                return max(0.25, min(float(raw), _MAX_RETRY_AFTER_SECONDS))
            except ValueError:
                pass
    return 1.0


def fallback_game(context: PersonalizationContext, game_type: str | None = None) -> GeneratedGame:
    category = game_type or preferred_categories(context)[0]
    topic = (
        context.shared_interests[0]
        if context.shared_interests
        else (context.interest_slugs[0] if context.interest_slugs else "everyday surprises")
    )
    prompts = {
        "would_you_rather": [
            (
                f"Would you rather plan a surprise date around {topic} or discover a new shared interest?",
                ["Plan a surprise", "Discover something new"],
            ),
            (
                f"Would you rather spend a free afternoon enjoying {topic} at home or out together?",
                ["At home", "Out together"],
            ),
            (
                "Would you rather choose the next date or let your partner surprise you?",
                ["I choose", "Surprise me"],
            ),
            (
                f"Would you rather revisit a favorite {topic} memory or make a brand-new one?",
                ["Revisit a favorite", "Make a new one"],
            ),
            (
                "Would you rather have a spontaneous mini-adventure or a carefully planned day?",
                ["Spontaneous", "Carefully planned"],
            ),
        ],
        "couple_trivia": [
            (
                f"Which {topic} experience would your partner choose for a perfect day?",
                ["A cozy favorite", "A new adventure", "A relaxing day"],
            ),
            (
                "What kind of small surprise is most likely to make your partner smile?",
                ["A thoughtful note", "A favorite treat", "An unexpected plan"],
            ),
            (
                "When your partner needs to recharge, what would they pick?",
                ["Quiet time", "A walk together", "Something comforting"],
            ),
            (
                f"Which new {topic} activity would your partner be most curious to try?",
                ["A class", "A day trip", "A relaxed night in"],
            ),
            (
                "What would your partner most want to remember from a great date?",
                ["A funny moment", "A heartfelt talk", "Trying something new"],
            ),
        ],
        "guess_your_partner": [
            (
                f"Guess which {topic} activity your partner would pick for your next date.",
                ["Something familiar", "Something new", "Let them decide"],
            ),
            (
                "Guess what your partner would choose for an unplanned free evening.",
                ["Go somewhere", "Stay in", "Ask me first"],
            ),
            (
                "Which little gesture would your partner appreciate most this week?",
                ["A check-in", "A helping hand", "A shared treat"],
            ),
            (
                "Guess which destination your partner would choose for a day together.",
                ["Nature", "A lively neighborhood", "A cozy home day"],
            ),
            (
                "What would your partner choose as the perfect end to a date?",
                ["A long chat", "A favorite dessert", "A peaceful walk"],
            ),
        ],
        "truth_or_dare": [
            (f"Choose a gentle Truth or Dare about {topic}.", ["Truth", "Dare"]),
            ("Choose a lighthearted Truth or Dare about a favorite shared moment.", ["Truth", "Dare"]),
            ("Choose a kind Truth or Dare that takes less than a minute.", ["Truth", "Dare"]),
            ("Choose a playful Truth or Dare about a future plan.", ["Truth", "Dare"]),
            ("Choose a thoughtful Truth or Dare to end this round.", ["Truth", "Dare"]),
        ],
        "this_or_that": [
            (
                f"For your next {topic} date, which would you choose?",
                ["Keep it simple", "Make it an adventure"],
            ),
            (
                "Date night: cook something together or find a new place?",
                ["Cook together", "Find a new place"],
            ),
            (
                "A perfect shared morning starts slowly or out exploring?",
                ["Slow morning", "Out exploring"],
            ),
            ("Choose a keepsake: a photo together or a note to remember?", ["A photo", "A note"]),
            (
                "For a little celebration: favorite dessert or favorite activity?",
                ["Dessert", "An activity"],
            ),
        ],
    }
    variations = {
        "would_you_rather": [
            ("Would you rather try a new activity together or revisit a favorite place?", ["Try something new", "Revisit a favorite"]),
            (f"Would you rather plan a {topic}-inspired afternoon or leave the day open?", ["Plan it", "Leave it open"]),
            ("Would you rather share one big surprise or several small thoughtful moments?", ["One big surprise", "Small moments"]),
            ("Would you rather make a keepsake or take a spontaneous photo together?", ["Make a keepsake", "Take a photo"]),
            ("Would you rather talk through a dream trip or choose a date for this week?", ["Dream trip", "This week's date"]),
        ],
        "couple_trivia": [
            ("Which kind of break would help your partner recharge most?", ["Quiet time", "Fresh air", "A favorite treat"]),
            ("What would your partner most enjoy learning together?", ["A recipe", "A new skill", "A curious fact"]),
            ("Which small celebration would your partner choose?", ["A note", "A shared snack", "A little outing"]),
            (f"Which {topic} plan would your partner be most curious to try?", ["A beginner class", "A day trip", "A relaxed evening"]),
            ("What would your partner pick for an easy weekend morning?", ["A slow breakfast", "A walk", "A spontaneous plan"]),
        ],
        "guess_your_partner": [
            ("Guess which kind of evening your partner would pick after a busy day.", ["Quiet and cozy", "A short outing", "A shared activity"]),
            ("Which thoughtful surprise would your partner choose today?", ["A kind message", "A favorite snack", "A little help"]),
            (f"Guess which {topic} plan your partner would try first.", ["A familiar favorite", "A new experience", "Ask me first"]),
            ("What would your partner choose for a free hour together?", ["A walk", "A chat", "A playful challenge"]),
            ("Guess how your partner would like to celebrate a small win.", ["Share a treat", "Take a break", "Tell someone"]),
        ],
        "truth_or_dare": [
            ("Choose a kind Truth or Dare about a small win this week.", ["Truth", "Dare"]),
            ("Choose a gentle Truth or Dare that helps you smile.", ["Truth", "Dare"]),
            ("Choose a light Truth or Dare about a shared tradition.", ["Truth", "Dare"]),
            ("Choose a low-pressure Truth or Dare about a favorite comfort.", ["Truth", "Dare"]),
            ("Choose a playful Truth or Dare for your next shared plan.", ["Truth", "Dare"]),
        ],
        "this_or_that": [
            ("For a free afternoon: a new place or a familiar favorite?", ["A new place", "A familiar favorite"]),
            (f"For a {topic} date: make it relaxed or make it adventurous?", ["Relaxed", "Adventurous"]),
            ("Choose a shared ritual: weekly check-in or spontaneous note?", ["Weekly check-in", "Spontaneous note"]),
            ("Pick a cozy evening: cook together or order a favorite?", ["Cook together", "Order a favorite"]),
            ("For your next memory: plan it carefully or leave room for surprise?", ["Plan carefully", "Leave room for surprise"]),
        ],
    }
    type_for_category = {
        "would_you_rather": "would_you_rather",
        "couple_trivia": "multiple_choice",
        "guess_your_partner": "guess_your_partner",
        "truth_or_dare": "truth_or_dare",
        "this_or_that": "this_or_that",
    }
    pool = prompts[category] + variations[category]
    start = context.history_count % (len(pool) - 4)
    selected = [pool[(start + offset) % len(pool)] for offset in range(5)]
    questions = []
    for index, (text, options) in enumerate(selected):
        question_type = type_for_category[category]
        kwargs = {}
        if category == "truth_or_dare":
            truth_prompts = [
                f"Share a favorite memory involving {topic}.",
                "Name one small thing your partner did recently that you appreciated.",
                "What new experience would you like to share together?",
                "Describe a moment when you felt especially understood.",
                "What is a simple plan you would enjoy making together?",
            ]
            dare_prompts = [
                "Give your partner a sincere compliment you have not said today.",
                "Share a song that reminds you of your partner and say why.",
                "Do a ten-second celebration dance together.",
                "Send your partner a kind message they can keep.",
                "Name three things you appreciate about your shared time.",
            ]
            kwargs = {"truth_prompt": truth_prompts[index], "dare_prompt": dare_prompts[index]}
        questions.append(
            GeneratedQuestion(question_text=text, question_type=question_type, options=options, **kwargs)
        )
    title_labels = {
        "couple_trivia": "Couple Trivia",
        "would_you_rather": "Would You Rather",
        "this_or_that": "This or That",
        "guess_your_partner": "Guess Your Partner",
        "truth_or_dare": "Truth or Dare",
    }
    edition = context.history_count + 1
    return GeneratedGame(
        title=f"{title_labels[category]}: {topic} (#{edition})",
        description="A quick, personal game to help you learn something new about each other.",
        category=category,
        estimated_duration=8,
        questions=questions,
    )


async def generate_game(
    context: PersonalizationContext, game_type: str | None = None
) -> tuple[GeneratedGame, str]:
    global _COOLDOWN_UNTIL_MONOTONIC
    if not settings.openai_api_key:
        return fallback_game(context, game_type), "fallback_no_api_key"
    if time.monotonic() < _COOLDOWN_UNTIL_MONOTONIC:
        logger.debug("Skipping OpenAI game generation during rate-limit cooldown; using fallback")
        return fallback_game(context, game_type), "fallback_ai_error"

    prompt = build_user_prompt(context) + (
        f" Requested game type: {game_type}. Return exactly this category."
        if game_type
        else ""
    )
    client = AsyncOpenAI(api_key=settings.openai_api_key, timeout=20.0, max_retries=0)
    try:
        for attempt in range(2):
            try:
                response = await client.responses.parse(
                    model=settings.openai_model,
                    input=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    text_format=GeneratedGame,
                )
                if response.output_parsed is None:
                    raise ValidationError.from_exception_data("GeneratedGame", [])
                if game_type and response.output_parsed.category != game_type:
                    raise ValueError("Provider returned a different game type than requested")
                return response.output_parsed, "openai"
            except RateLimitError as exc:
                code = _rate_limit_code(exc) or "rate_limit"
                if _is_quota_exhausted(exc):
                    _COOLDOWN_UNTIL_MONOTONIC = time.monotonic() + _QUOTA_EXHAUSTED_COOLDOWN_SECONDS
                    logger.warning(
                        "OpenAI quota exhausted (%s); using local fallback for %.0fs",
                        code,
                        _QUOTA_EXHAUSTED_COOLDOWN_SECONDS,
                    )
                    break
                if attempt == 0:
                    delay = _retry_delay_seconds(exc)
                    logger.warning(
                        "Game generation attempt 1 hit RateLimitError (%s); retrying in %.2fs",
                        code,
                        delay,
                    )
                    await asyncio.sleep(delay)
                else:
                    _COOLDOWN_UNTIL_MONOTONIC = time.monotonic() + _TRANSIENT_RATE_LIMIT_COOLDOWN_SECONDS
                    logger.warning(
                        "Game generation attempt 2 hit RateLimitError (%s); using local fallback for %.0fs",
                        code,
                        _TRANSIENT_RATE_LIMIT_COOLDOWN_SECONDS,
                    )
            except (OpenAIError, ValidationError, TimeoutError, ValueError) as exc:
                logger.warning(
                    "Game generation attempt %s failed (%s)", attempt + 1, type(exc).__name__
                )
                if attempt == 0:
                    await asyncio.sleep(0.1)
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            await close()
    return fallback_game(context, game_type), "fallback_ai_error"
