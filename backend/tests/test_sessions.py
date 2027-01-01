import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


def create_user(client: TestClient, email: str, name: str) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "secure-password-123", "display_name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _couple_and_game(client: TestClient) -> tuple[dict, dict, dict, str]:
    first = create_user(client, "session-one@example.com", "One")
    second = create_user(client, "session-two@example.com", "Two")
    first_headers = headers(first["access_token"])
    second_headers = headers(second["access_token"])
    couple = client.post("/api/v1/couples", headers=first_headers, json={"name": "Together"})
    assert couple.status_code == 201, couple.text
    accepted = client.post(
        "/api/v1/couples/accept",
        headers=second_headers,
        json={"invite_code": couple.json()["invite_code"]},
    )
    assert accepted.status_code == 200, accepted.text
    generated = client.post(
        "/api/v1/games/generate", headers=first_headers, json={"couple_id": couple.json()["id"]}
    )
    assert generated.status_code == 201, generated.text
    return first, second, generated.json(), couple.json()["id"]


def _session(client: TestClient, game: dict, token: str) -> dict:
    response = client.post(
        f"/api/v1/games/{game['id']}/sessions", headers=headers(token)
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_two_partner_session_answers_privacy_and_completion(client: TestClient) -> None:
    first, second, game, _ = _couple_and_game(client)
    first_session = _session(client, game, first["access_token"])
    session_id = first_session["id"]
    second_join = client.post(
        f"/api/v1/sessions/{session_id}/join", headers=headers(second["access_token"])
    )
    assert second_join.status_code == 200, second_join.text
    assert len(second_join.json()["session"]["participants"]) == 2

    first_ready = client.post(
        f"/api/v1/sessions/{session_id}/start", headers=headers(first["access_token"])
    )
    assert first_ready.status_code == 200
    assert first_ready.json()["session"]["status"] == "waiting"
    second_ready = client.post(
        f"/api/v1/sessions/{session_id}/start", headers=headers(second["access_token"])
    )
    assert second_ready.status_code == 200
    assert second_ready.json()["session"]["status"] == "active"

    for question in game["questions"]:
        first_answer = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=headers(first["access_token"]),
            json={"question_id": question["id"], "answer": {"value": question["options"][0]}},
        )
        assert first_answer.status_code == 200, first_answer.text
        assert first_answer.json()["partner_answer_submitted"] is False
        assert first_answer.json()["revealed_answers"] is None
        duplicate = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=headers(first["access_token"]),
            json={"question_id": question["id"], "answer": {"value": question["options"][0]}},
        )
        assert duplicate.status_code == 409
        partner_answer = client.post(
            f"/api/v1/sessions/{session_id}/answers",
            headers=headers(second["access_token"]),
            json={"question_id": question["id"], "answer": {"value": question["options"][-1]}},
        )
        assert partner_answer.status_code == 200, partner_answer.text
        assert len(partner_answer.json()["revealed_answers"]) == 2
        progressed = client.post(
            f"/api/v1/sessions/{session_id}/next", headers=headers(first["access_token"])
        )
        assert progressed.status_code == 200, progressed.text

    assert progressed.json()["session"]["status"] == "completed"
    results = client.get(
        f"/api/v1/sessions/{session_id}/results", headers=headers(first["access_token"])
    )
    assert results.status_code == 200
    assert len(results.json()["answers"]) == len(game["questions"]) * 2
    replay = _session(client, game, first["access_token"])
    assert replay["id"] != session_id
    assert replay["status"] == "waiting"
    assert len(replay["participants"]) == 1


def test_session_access_is_limited_to_two_couple_members(client: TestClient) -> None:
    first, second, game, _ = _couple_and_game(client)
    session = _session(client, game, first["access_token"])
    outsider = create_user(client, "session-outsider@example.com", "Outsider")
    forbidden = client.get(
        f"/api/v1/sessions/{session['id']}", headers=headers(outsider["access_token"])
    )
    assert forbidden.status_code == 403
    joined = client.post(
        f"/api/v1/sessions/{session['id']}/join", headers=headers(second["access_token"])
    )
    assert joined.status_code == 200
    third = create_user(client, "session-third@example.com", "Third")
    # Even a member of another couple cannot join this couple's session.
    rejected = client.post(
        f"/api/v1/sessions/{session['id']}/join", headers=headers(third["access_token"])
    )
    assert rejected.status_code == 403
    unauthenticated = client.get(f"/api/v1/sessions/{session['id']}")
    assert unauthenticated.status_code == 401


def test_session_create_is_idempotent_and_websocket_recovers_state(client: TestClient) -> None:
    first, _, game, _ = _couple_and_game(client)
    session = _session(client, game, first["access_token"])
    again = _session(client, game, first["access_token"])
    assert again["id"] == session["id"]
    with client.websocket_connect(
        f"/api/v1/ws/sessions/{session['id']}",
        subprotocols=["togetherai.v1", f"bearer.{first['access_token']}"],
    ) as socket:
        assert socket.receive_json()["event"] == "session_joined"
        recovered = socket.receive_json()
        assert recovered["event"] == "session_state"
        assert recovered["payload"]["id"] == session["id"]
        socket.send_json({"event": "heartbeat"})
        assert socket.receive_json()["event"] == "heartbeat"
        socket.send_json({"event": "request_session_state"})
        assert socket.receive_json()["event"] == "session_state"

    with (
        pytest.raises(WebSocketDisconnect) as error,
        client.websocket_connect(f"/api/v1/ws/sessions/{session['id']}") as socket,
    ):
        socket.receive_json()
    assert error.value.code == 4401


def test_websocket_partner_presence_and_answer_reveal(client: TestClient) -> None:
    first, second, game, _ = _couple_and_game(client)
    session = _session(client, game, first["access_token"])
    session_id = session["id"]
    client.post(f"/api/v1/sessions/{session_id}/join", headers=headers(second["access_token"]))
    client.post(f"/api/v1/sessions/{session_id}/start", headers=headers(first["access_token"]))
    client.post(f"/api/v1/sessions/{session_id}/start", headers=headers(second["access_token"]))
    first_url = f"/api/v1/ws/sessions/{session_id}"
    second_url = f"/api/v1/ws/sessions/{session_id}"
    with client.websocket_connect(
        first_url, subprotocols=["togetherai.v1", f"bearer.{first['access_token']}"]
    ) as first_socket:
        assert first_socket.receive_json()["event"] == "session_joined"
        assert first_socket.receive_json()["event"] == "session_state"
        with client.websocket_connect(
            second_url, subprotocols=["togetherai.v1", f"bearer.{second['access_token']}"]
        ) as second_socket:
            assert second_socket.receive_json()["event"] == "session_joined"
            assert second_socket.receive_json()["event"] == "session_state"
            assert second_socket.receive_json()["event"] == "partner_joined"
            assert first_socket.receive_json()["event"] == "partner_joined"
            question = game["questions"][0]
            first_socket.send_json(
                {
                    "event": "submit_answer",
                    "question_id": question["id"],
                    "answer": {"value": question["options"][0]},
                }
            )
            assert first_socket.receive_json()["event"] == "answer_submitted"
            assert first_socket.receive_json()["event"] == "progress_updated"
            assert second_socket.receive_json()["event"] == "progress_updated"
            assert second_socket.receive_json()["event"] == "partner_answered"
            second_socket.send_json(
                {
                    "event": "submit_answer",
                    "question_id": question["id"],
                    "answer": {"value": question["options"][-1]},
                }
            )
            assert second_socket.receive_json()["event"] == "answer_submitted"
            assert second_socket.receive_json()["event"] == "progress_updated"
            assert first_socket.receive_json()["event"] == "progress_updated"
            assert first_socket.receive_json()["event"] == "partner_answered"
            revealed = first_socket.receive_json()
            assert revealed["event"] == "answers_revealed"
            assert len(revealed["payload"]["answers"]) == 2
        assert first_socket.receive_json()["event"] == "partner_disconnected"
        with client.websocket_connect(
            second_url,
            subprotocols=["togetherai.v1", f"bearer.{second['access_token']}"]
        ) as reconnected_socket:
            assert first_socket.receive_json()["event"] == "partner_reconnected"
            assert reconnected_socket.receive_json()["event"] == "session_joined"
            recovered = reconnected_socket.receive_json()
            assert recovered["event"] == "session_state"
            assert recovered["payload"]["status"] == "active"


def test_session_create_returns_existing_waiting_session(client: TestClient) -> None:
    first, _, game, _ = _couple_and_game(client)
    initial = _session(client, game, first["access_token"])
    repeated = _session(client, game, first["access_token"])
    assert repeated["id"] == initial["id"]
    assert repeated["status"] == "waiting"
