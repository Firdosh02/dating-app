import pytest
from fastapi.testclient import TestClient


def register(client: TestClient, email: str) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "secure-password-123", "display_name": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def couple(client: TestClient) -> tuple[dict, dict, dict[str, str]]:
    one = register(client, "multi-one@example.com")
    two = register(client, "multi-two@example.com")
    headers = auth(one["access_token"])
    created = client.post("/api/v1/couples", headers=headers, json={"name": "Two Players"})
    assert created.status_code == 201, created.text
    joined = client.post(
        "/api/v1/couples/accept",
        headers=auth(two["access_token"]),
        json={"invite_code": created.json()["invite_code"]},
    )
    assert joined.status_code == 200, joined.text
    return one, two, headers


def generate(client: TestClient, headers: dict[str, str], game_type: str, key: str) -> dict:
    response = client.post(
        "/api/v1/games/generate",
        headers={**headers, "Idempotency-Key": key},
        json={"game_type": game_type},
    )
    assert response.status_code == 201, response.text
    return response.json()


def active_session(client: TestClient, game: dict, one: dict, two: dict) -> str:
    session = client.post(
        f"/api/v1/games/{game['id']}/sessions", headers=auth(one["access_token"])
    )
    assert session.status_code == 200, session.text
    session_id = session.json()["id"]
    joined = client.post(
        f"/api/v1/sessions/{session_id}/join", headers=auth(two["access_token"])
    )
    assert joined.status_code == 200, joined.text
    for user in (one, two):
        started = client.post(
            f"/api/v1/sessions/{session_id}/start", headers=auth(user["access_token"])
        )
        assert started.status_code == 200, started.text
    return session_id


def test_on_demand_types_idempotency_and_daily_independence(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.ai.generator.settings.openai_api_key", "")
    _one, _two, headers = couple(client)
    types = client.get("/api/v1/games/types", headers=headers)
    assert types.status_code == 200
    assert {item["game_type"] for item in types.json()} == {
        "couple_trivia", "would_you_rather", "this_or_that", "guess_your_partner", "truth_or_dare"
    }

    first = generate(client, headers, "this_or_that", "on-demand-this-001")
    duplicate = generate(client, headers, "this_or_that", "on-demand-this-001")
    another = generate(client, headers, "this_or_that", "on-demand-this-002")
    assert first["id"] == duplicate["id"]
    assert first["id"] != another["id"]
    assert first["generation_type"] == "on_demand"
    assert first["game_date"] is None
    assert first["game_type"] == "this_or_that"
    assert all(question["question_type"] == "this_or_that" for question in first["questions"])
    assert all(len(question["options"]) == 2 for question in first["questions"])
    assert [q["question_text"] for q in first["questions"]] != [
        q["question_text"] for q in another["questions"]
    ]
    wrong_reuse = client.post(
        "/api/v1/games/generate",
        headers={**headers, "Idempotency-Key": "on-demand-this-001"},
        json={"game_type": "couple_trivia"},
    )
    assert wrong_reuse.status_code == 409

    daily = client.post(
        "/api/v1/games/generate/daily", headers=headers, json={"couple_id": client.get(
            "/api/v1/couples/me", headers=headers
        ).json()["id"]},
    )
    assert daily.status_code == 201, daily.text
    assert daily.json()["generation_type"] == "daily"
    assert daily.json()["id"] not in {first["id"], another["id"]}
    history = client.get("/api/v1/games", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 3  # two unique on-demand plus one daily and no duplicate key row
    analytics = client.get("/api/v1/analytics/games?period=all", headers=headers)
    assert analytics.status_code == 200, analytics.text
    assert analytics.json()["games_by_type"]["this_or_that"] == 2
    assert analytics.json()["generation_modes"] == {"daily": 1, "on_demand": 2}
    assert client.post(
        "/api/v1/games/generate", headers=headers, json={"game_type": "couple_trivia"}
    ).status_code == 422

    for kind in ("couple_trivia", "would_you_rather", "guess_your_partner", "truth_or_dare"):
        game = generate(client, headers, kind, f"on-demand-{kind}-001")
        assert game["category"] == kind
        assert len(game["questions"]) >= 5


def test_guess_your_partner_hides_predictions_and_persists_accuracy(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.ai.generator.settings.openai_api_key", "")
    one, two, headers = couple(client)
    game = generate(client, headers, "guess_your_partner", "guess-rounds-001")
    session_id = active_session(client, game, one, two)

    for question in game["questions"]:
        predictor = one if question["position"] % 2 else two
        answerer = two if predictor is one else one
        prediction_value = question["options"][0]
        actual_value = question["options"][0]
        prediction = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=auth(predictor["access_token"]),
            json={"question_id": question["id"], "answer": {"kind": "prediction", "value": prediction_value}},
        )
        assert prediction.status_code == 200, prediction.text
        assert prediction.json()["revealed_answers"] is None
        private_state = client.get(
            f"/api/v1/sessions/{session_id}", headers=auth(answerer["access_token"])
        ).json()
        assert private_state["revealed_answers"] is None
        actual = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=auth(answerer["access_token"]),
            json={"question_id": question["id"], "answer": {"kind": "actual", "value": actual_value}},
        )
        assert actual.status_code == 200, actual.text
        assert len(actual.json()["revealed_answers"]) == 2
        next_response = client.post(
            f"/api/v1/sessions/{session_id}/next", headers=auth(one["access_token"])
        )
        assert next_response.status_code == 200, next_response.text

    results = client.get(
        f"/api/v1/sessions/{session_id}/results", headers=auth(two["access_token"])
    )
    assert results.status_code == 200, results.text
    assert results.json()["results"]["correct_predictions"] == len(game["questions"])
    assert results.json()["results"]["prediction_accuracy_percent"] == 100.0
    assert results.json()["results"]["total_score"] == len(game["questions"])


def test_truth_or_dare_turn_prompt_privacy_pass_and_results(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.ai.generator.settings.openai_api_key", "")
    one, two, headers = couple(client)
    game = generate(client, headers, "truth_or_dare", "truth-dare-round-001")
    assert all(question["content"] == {} for question in game["questions"])
    assert all(question["options"] == ["Truth", "Dare"] for question in game["questions"])
    session_id = active_session(client, game, one, two)

    for question in game["questions"]:
        actor = one if question["position"] % 2 else two
        partner = two if actor is one else one
        if question["position"] % 3 == 0:
            selection = client.post(
                f"/api/v1/sessions/{session_id}/pass",
                headers=auth(actor["access_token"]), json={"reason": "Skip this round"},
            )
            assert selection.status_code == 200, selection.text
        else:
            choice = "truth" if question["position"] % 2 else "dare"
            selection = client.post(
                f"/api/v1/sessions/{session_id}/truth-or-dare/select",
                headers=auth(actor["access_token"]), json={"choice": choice},
            )
            assert selection.status_code == 200, selection.text
            assert selection.json()["current_question"]["content"]["prompt"]
        partner_state = client.get(
            f"/api/v1/sessions/{session_id}", headers=auth(partner["access_token"])
        ).json()
        assert partner_state["current_question"]["content"] == {}
        assert partner_state["revealed_answers"] is None
        if question["position"] % 3 != 0:
            if question["position"] % 2:
                response = client.post(
                    f"/api/v1/sessions/{session_id}/truth-or-dare/respond",
                    headers=auth(actor["access_token"]), json={"response": "A kind and optional answer."},
                )
            else:
                response = client.post(
                    f"/api/v1/sessions/{session_id}/truth-or-dare/complete",
                    headers=auth(actor["access_token"]), json={"completed": True},
                )
            assert response.status_code == 200, response.text
        next_response = client.post(
            f"/api/v1/sessions/{session_id}/next", headers=auth(partner["access_token"])
        )
        assert next_response.status_code == 200, next_response.text

    result = client.get(
        f"/api/v1/sessions/{session_id}/results", headers=auth(one["access_token"])
    )
    assert result.status_code == 200, result.text
    assert result.json()["results"]["completed_prompts"] == len(game["questions"]) - 1
    assert result.json()["results"]["passed_prompts"] == 1
    assert result.json()["results"]["participating_turns"] == len(game["questions"])


def test_game_type_answer_rules_reject_wrong_roles_and_unrelated_actions(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.ai.generator.settings.openai_api_key", "")
    one, two, headers = couple(client)
    game = generate(client, headers, "guess_your_partner", "guess-rules-001")
    session_id = active_session(client, game, one, two)
    question = game["questions"][0]
    wrong_role = client.post(
        f"/api/v1/sessions/{session_id}/answers",
        headers=auth(one["access_token"]),
        json={"question_id": question["id"], "answer": {"kind": "actual", "value": question["options"][0]}},
    )
    assert wrong_role.status_code == 422
    bad_option = client.post(
        f"/api/v1/sessions/{session_id}/answers",
        headers=auth(one["access_token"]),
        json={"question_id": question["id"], "answer": {"kind": "prediction", "value": "not an option"}},
    )
    assert bad_option.status_code == 422
    no_idempotency = client.post(
        "/api/v1/games/generate", headers=headers, json={"game_type": "couple_trivia"}
    )
    assert no_idempotency.status_code == 422


@pytest.mark.parametrize("game_type", ["would_you_rather", "this_or_that"])
def test_preference_game_reveals_both_choices_and_persists_match_score(
    client: TestClient, monkeypatch, game_type: str
) -> None:
    monkeypatch.setattr("app.ai.generator.settings.openai_api_key", "")
    one, two, headers = couple(client)
    game = generate(client, headers, game_type, f"preference-{game_type}-001")
    session_id = active_session(client, game, one, two)

    for question in game["questions"]:
        first_choice = question["options"][0]
        second_choice = question["options"][-1] if question["position"] == 2 else first_choice
        first = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=auth(one["access_token"]),
            json={"question_id": question["id"], "answer": {"value": first_choice}},
        )
        assert first.status_code == 200, first.text
        assert first.json()["revealed_answers"] is None
        second = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=auth(two["access_token"]),
            json={"question_id": question["id"], "answer": {"value": second_choice}},
        )
        assert second.status_code == 200, second.text
        assert len(second.json()["revealed_answers"]) == 2
        next_state = client.post(
            f"/api/v1/sessions/{session_id}/next", headers=auth(one["access_token"])
        )
        assert next_state.status_code == 200, next_state.text

    results = client.get(
        f"/api/v1/sessions/{session_id}/results", headers=auth(two["access_token"])
    )
    assert results.status_code == 200, results.text
    assert results.json()["results"]["questions_compared"] == len(game["questions"])
    assert results.json()["results"]["matching_answers"] == len(game["questions"]) - 1
