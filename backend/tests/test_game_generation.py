from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.ai.generator import fallback_game
from app.ai.personalization import PersonalizationContext
from app.ai.schemas import GeneratedGame, GeneratedQuestion


def create_user(client: TestClient, email: str, name: str) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "secure-password-123", "display_name": name},
    )
    assert response.status_code == 201
    return response.json()


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def two_member_couple(client: TestClient) -> tuple[str, str]:
    first = create_user(client, "game-one@example.com", "One")
    second = create_user(client, "game-two@example.com", "Two")
    one_headers, two_headers = headers(first["access_token"]), headers(second["access_token"])
    created = client.post("/api/v1/couples", headers=one_headers, json={"name": "Together"})
    assert created.status_code == 201
    accepted = client.post(
        "/api/v1/couples/accept",
        headers=two_headers,
        json={"invite_code": created.json()["invite_code"]},
    )
    assert accepted.status_code == 200
    return created.json()["id"], one_headers["Authorization"].removeprefix("Bearer ")


def test_generate_daily_game_uses_fallback_and_is_idempotent(
    client: TestClient, monkeypatch
) -> None:
    couple_id, token = two_member_couple(client)
    monkeypatch.setattr("app.ai.generator.settings.openai_api_key", "")
    auth = headers(token)
    first = client.post("/api/v1/games/generate", headers=auth, json={"couple_id": couple_id})
    second = client.post("/api/v1/games/generate", headers=auth, json={"couple_id": couple_id})
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["generation_metadata"]["provider"] == "fallback_no_api_key"
    assert 5 <= len(first.json()["questions"]) <= 10
    daily = client.get(f"/api/v1/games/daily?couple_id={couple_id}", headers=auth)
    assert daily.status_code == 200
    assert daily.json()["id"] == first.json()["id"]


def test_generation_rejects_non_member(client: TestClient) -> None:
    couple_id, _ = two_member_couple(client)
    outsider = create_user(client, "outsider@example.com", "Outsider")
    response = client.post(
        "/api/v1/games/generate",
        headers=headers(outsider["access_token"]),
        json={"couple_id": couple_id},
    )
    assert response.status_code == 403


def test_fallback_questions_are_distinct_for_every_category() -> None:
    categories = [
        "would_you_rather",
        "couple_trivia",
        "guess_your_partner",
        "truth_or_dare",
        "this_or_that",
    ]
    for category in categories:
        scores = {name: -10.0 for name in categories}
        scores[category] = 10.0
        context = PersonalizationContext(("adventure",), (), scores, (), 0)
        game = fallback_game(context)
        prompts = [question.question_text for question in game.questions]
        assert len(prompts) == 5
        assert len(set(prompts)) == 5


async def test_generator_accepts_mocked_structured_response(monkeypatch) -> None:
    from app.ai import generator

    expected = GeneratedGame(
        title="Shared discoveries",
        description="A short game for learning about each other.",
        category="couple_trivia",
        estimated_duration=8,
        questions=[
            GeneratedQuestion(
                question_text=f"Which shared plan sounds best today, choice {i}?",
                question_type="multiple_choice",
                options=["Stay in", "Go out"],
            )
            for i in range(5)
        ],
    )

    class Parsed:
        output_parsed = expected

    class Responses:
        parse = AsyncMock(return_value=Parsed())

    class Client:
        responses = Responses()

    monkeypatch.setattr(generator, "AsyncOpenAI", lambda **_: Client())
    monkeypatch.setattr(generator.settings, "openai_api_key", "test-key")
    context = PersonalizationContext(("food",), ("food",), {"couple_trivia": 3.0}, (), 0)
    game, provider = await generator.generate_game(context)
    assert provider == "openai"
    assert game == expected
    Responses.parse.assert_awaited_once()
