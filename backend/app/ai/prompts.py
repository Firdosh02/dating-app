import json

from app.ai.personalization import PersonalizationContext, preferred_categories

SYSTEM_PROMPT = """Create a warm, inclusive game for two consenting adult partners. Return only data matching the requested schema. Use both partners' interest sets, shared interests, and recent game history to vary the questions. Do not include or infer private answers. Avoid identifying details, medical information, coercion, sexual pressure, dangerous dares, or tasks involving strangers or money. Truth and Dare prompts must be optional, low-pressure, safe at home, and easy to pass. Use the distinct question type required for the requested game category. Make 5 to 10 concise, varied questions."""


def build_user_prompt(context: PersonalizationContext) -> str:
    payload = {
        "interests": context.interest_slugs,
        "partner_1_interests": context.partner_interests[0],
        "partner_2_interests": context.partner_interests[1],
        "shared_interests": context.shared_interests,
        "preferred_categories": preferred_categories(context),
        "recent_categories_to_deemphasize": context.recent_categories,
        "history_count": context.history_count,
        "recent_game_types": context.recent_game_types,
        "recent_question_texts_to_avoid": context.recent_questions,
        "requirements": "Select one preferred category and personalize from interests. Never include names, emails, or account identifiers.",
    }
    return json.dumps(payload, separators=(",", ":"))
