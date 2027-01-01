from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import get_session
from app.main import app
from app.modules.analytics.models import AnalyticsEventType, InteractionEvent
from app.modules.analytics.service import record_event, sanitize_metadata
from app.modules.games.models import Game, GameQuestion
from app.modules.sessions.models import GameSession, SessionParticipant


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, email: str, name: str) -> tuple[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "password123", "display_name": name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["access_token"], data["user"]["id"]


def _create_couple_with_partner(
    client: TestClient, prefix: str
) -> tuple[str, str, str, str, str]:
    token_a, user_a = _register(client, f"{prefix}_a@example.com", f"{prefix} A")
    token_b, user_b = _register(client, f"{prefix}_b@example.com", f"{prefix} B")
    couple_resp = client.post(
        "/api/v1/couples",
        json={"name": f"{prefix} Couple"},
        headers=_auth_header(token_a),
    )
    assert couple_resp.status_code == 201, couple_resp.text
    couple_data = couple_resp.json()
    invite_code = couple_data["invite_code"]
    couple_id = couple_data["id"]

    accept_resp = client.post(
        "/api/v1/couples/accept",
        json={"invite_code": invite_code},
        headers=_auth_header(token_b),
    )
    assert accept_resp.status_code == 200, accept_resp.text
    return token_a, token_b, user_a, user_b, couple_id


from contextlib import asynccontextmanager


@asynccontextmanager
async def _db_session_ctx():
    override = app.dependency_overrides[get_session]
    async for session in override():
        yield session


def _complete_game_flow(client: TestClient, token_a: str, token_b: str, couple_id: str) -> dict:
    gen_resp = client.post(
        "/api/v1/games/generate",
        json={"couple_id": couple_id},
        headers=_auth_header(token_a),
    )
    assert gen_resp.status_code == 201, gen_resp.text
    game = gen_resp.json()

    sess_resp = client.post(
        f"/api/v1/games/{game['id']}/sessions",
        headers=_auth_header(token_a),
    )
    assert sess_resp.status_code == 200, sess_resp.text
    session_id = sess_resp.json()["id"]

    assert client.post(
        f"/api/v1/sessions/{session_id}/join",
        headers=_auth_header(token_b),
    ).status_code == 200

    assert client.post(
        f"/api/v1/sessions/{session_id}/start",
        headers=_auth_header(token_a),
    ).status_code == 200
    assert client.post(
        f"/api/v1/sessions/{session_id}/start",
        headers=_auth_header(token_b),
    ).status_code == 200

    for idx, question in enumerate(game["questions"]):
        answer_val = (
            question["options"][0]
            if question["question_type"] in {"multiple_choice", "this_or_that"} and question["options"]
            else f"Secret private answer {idx}"
        )
        assert client.post(
            f"/api/v1/sessions/{session_id}/answers",
            json={"question_id": question["id"], "answer": {"value": answer_val}},
            headers=_auth_header(token_a),
        ).status_code == 200
        assert client.post(
            f"/api/v1/sessions/{session_id}/answers",
            json={"question_id": question["id"], "answer": {"value": answer_val}},
            headers=_auth_header(token_b),
        ).status_code == 200
        next_resp = client.post(
            f"/api/v1/sessions/{session_id}/next",
            headers=_auth_header(token_a),
        )
        assert next_resp.status_code == 200, next_resp.text

    return game


def test_metadata_sanitization_strips_private_fields():
    cleaned = sanitize_metadata(
        {
            "question_position": 2,
            "answer": "private text",
            "value": "secret",
            "password": "pw",
            "email": "a@example.com",
            "nested": {"answer_text": "hidden", "category": "travel"},
        }
    )
    assert cleaned == {"question_position": 2, "nested": {"category": "travel"}}


def test_unauthorized_and_missing_couple_rejected(client: TestClient):
    for endpoint in (
        "/api/v1/analytics/overview",
        "/api/v1/analytics/couple",
        "/api/v1/analytics/games",
        "/api/v1/analytics/activity",
    ):
        assert client.get(endpoint).status_code == 401

    token, _ = _register(client, "solo@example.com", "Solo")
    assert client.get("/api/v1/analytics/overview", headers=_auth_header(token)).status_code == 404


def test_empty_analytics_for_new_couple(client: TestClient):
    token_a, _, _, _, couple_id = _create_couple_with_partner(client, "empty")
    overview = client.get("/api/v1/analytics/overview", headers=_auth_header(token_a))
    assert overview.status_code == 200
    body = overview.json()
    assert body["couple_id"] == couple_id
    assert body["total_games_generated"] == 0
    assert body["total_games_started"] == 0
    assert body["total_games_completed"] == 0
    assert body["total_questions_answered"] == 0
    assert body["total_sessions_abandoned"] == 0
    assert body["average_game_duration_seconds"] is None
    assert body["game_completion_rate"] == 0.0

    games = client.get("/api/v1/analytics/games", headers=_auth_header(token_a))
    assert games.status_code == 200
    assert games.json()["categories"] == []
    assert games.json()["participation"]["total_sessions"] == 0

    activity = client.get("/api/v1/analytics/activity", headers=_auth_header(token_a))
    assert activity.status_code == 200
    event_types = {item["event_type"] for item in activity.json()["items"]}
    assert AnalyticsEventType.COUPLE_CREATED in event_types
    assert AnalyticsEventType.PARTNER_JOINED in event_types


async def test_duplicate_event_prevention(client: TestClient):
    _, _, user_a, _, couple_id = _create_couple_with_partner(client, "dedup")
    from uuid import UUID

    async with _db_session_ctx() as db:
        key = "test_unique_event:123"
        first = await record_event(
            db,
            event_type=AnalyticsEventType.GAME_STARTED,
            couple_id=UUID(couple_id),
            user_id=UUID(user_a),
            idempotency_key=key,
        )
        second = await record_event(
            db,
            event_type=AnalyticsEventType.GAME_STARTED,
            couple_id=UUID(couple_id),
            user_id=UUID(user_a),
            idempotency_key=key,
        )
        assert first is not None
        assert second is not None
        assert first.id == second.id

        rows = (
            await db.scalars(
                select(InteractionEvent).where(InteractionEvent.idempotency_key == key)
            )
        ).all()
        assert len(rows) == 1


async def test_full_lifecycle_tracking_and_privacy(client: TestClient):
    token_a, token_b, _, _, couple_id = _create_couple_with_partner(client, "flow")
    assert client.put(
        "/api/v1/users/interests",
        json={"interests": ["travel", "food"]},
        headers=_auth_header(token_a),
    ).status_code == 200

    game = _complete_game_flow(client, token_a, token_b, couple_id)
    question_count = len(game["questions"])

    overview_resp = client.get("/api/v1/analytics/overview?period=30d", headers=_auth_header(token_a))
    assert overview_resp.status_code == 200
    overview = overview_resp.json()
    assert overview["total_games_generated"] == 1
    assert overview["total_games_started"] == 1
    assert overview["total_games_completed"] == 1
    assert overview["total_questions_answered"] == question_count * 2
    assert overview["total_sessions_abandoned"] == 0
    assert overview["game_completion_rate"] == 100.0
    assert overview["average_game_duration_seconds"] is not None

    couple_resp = client.get("/api/v1/analytics/couple?period=all", headers=_auth_header(token_a))
    assert couple_resp.status_code == 200
    couple_data = couple_resp.json()
    assert couple_data["total_games_played_together"] == 1
    assert couple_data["total_questions_answered_together"] == question_count * 2
    assert len(couple_data["most_played_categories"]) == 1
    assert couple_data["most_played_categories"][0]["category"] == game["category"]
    assert len(couple_data["engagement_trends"]) >= 1

    games_resp = client.get("/api/v1/analytics/games?period=30d", headers=_auth_header(token_a))
    assert games_resp.status_code == 200
    games_data = games_resp.json()
    assert games_data["generated_count"] == 1
    assert games_data["completed_count"] == 1
    assert games_data["participation"]["two_partner_sessions"] == 1
    assert games_data["participation"]["participation_rate"] == 100.0

    # Verify private answer content is NOT stored in any InteractionEvent metadata
    async with _db_session_ctx() as db:
        events = (await db.scalars(select(InteractionEvent))).all()
        event_types = {ev.event_type for ev in events}
        assert AnalyticsEventType.USER_REGISTERED in event_types
        assert AnalyticsEventType.COUPLE_CREATED in event_types
        assert AnalyticsEventType.PARTNER_JOINED in event_types
        assert AnalyticsEventType.INTERESTS_UPDATED in event_types
        assert AnalyticsEventType.GAME_GENERATED in event_types
        assert AnalyticsEventType.GAME_STARTED in event_types
        assert AnalyticsEventType.QUESTION_ANSWERED in event_types
        assert AnalyticsEventType.GAME_COMPLETED in event_types
        assert AnalyticsEventType.SESSION_DURATION in event_types

        for ev in events:
            meta_str = str(ev.metadata_json).lower()
            assert "secret private answer" not in meta_str
            assert "password123" not in meta_str


def test_date_filtering_and_validation(client: TestClient):
    token_a, token_b, _, _, couple_id = _create_couple_with_partner(client, "dates")
    _complete_game_flow(client, token_a, token_b, couple_id)

    # Invalid range: start_date > end_date
    bad_range = client.get(
        "/api/v1/analytics/overview?start_date=2026-12-10&end_date=2026-12-01",
        headers=_auth_header(token_a),
    )
    assert bad_range.status_code == 422

    # Conflicting period + explicit dates
    conflict = client.get(
        "/api/v1/analytics/overview?period=7d&start_date=2026-12-01",
        headers=_auth_header(token_a),
    )
    assert conflict.status_code == 422

    # Past date range returns zeroed results
    past_start = (datetime.now(UTC) - timedelta(days=30)).date().isoformat()
    past_end = (datetime.now(UTC) - timedelta(days=10)).date().isoformat()
    empty_past = client.get(
        f"/api/v1/analytics/overview?start_date={past_start}&end_date={past_end}",
        headers=_auth_header(token_a),
    )
    assert empty_past.status_code == 200
    assert empty_past.json()["total_games_generated"] == 0

    # Today's date range includes the game
    today_iso = datetime.now(UTC).date().isoformat()
    today_resp = client.get(
        f"/api/v1/analytics/overview?start_date={today_iso}&end_date={today_iso}",
        headers=_auth_header(token_a),
    )
    assert today_resp.status_code == 200
    assert today_resp.json()["total_games_generated"] == 1


def test_activity_pagination(client: TestClient):
    token_a, token_b, _, _, couple_id = _create_couple_with_partner(client, "page")
    _complete_game_flow(client, token_a, token_b, couple_id)

    page1 = client.get(
        "/api/v1/analytics/activity?period=30d&page=1&page_size=3",
        headers=_auth_header(token_a),
    )
    assert page1.status_code == 200
    d1 = page1.json()
    assert d1["page"] == 1
    assert d1["page_size"] == 3
    assert len(d1["items"]) == 3
    assert d1["total"] > 3
    assert d1["total_pages"] >= 2

    page2 = client.get(
        "/api/v1/analytics/activity?period=30d&page=2&page_size=3",
        headers=_auth_header(token_a),
    )
    assert page2.status_code == 200
    d2 = page2.json()
    assert d2["page"] == 2
    ids1 = {item["id"] for item in d1["items"]}
    ids2 = {item["id"] for item in d2["items"]}
    assert ids1.isdisjoint(ids2)


def test_cross_couple_isolation(client: TestClient):
    token_a1, token_a2, _, _, couple_a = _create_couple_with_partner(client, "isoa")
    token_b1, _, _, _, couple_b = _create_couple_with_partner(client, "isob")

    _complete_game_flow(client, token_a1, token_a2, couple_a)

    # Even if couple B passes a query param couple_id=couple_a, it must be ignored
    overview_b = client.get(
        f"/api/v1/analytics/overview?couple_id={couple_a}",
        headers=_auth_header(token_b1),
    )
    assert overview_b.status_code == 200
    data_b = overview_b.json()
    assert data_b["couple_id"] == couple_b
    assert data_b["total_games_generated"] == 0
    assert data_b["total_games_completed"] == 0
    assert data_b["total_questions_answered"] == 0

    activity_b = client.get(
        "/api/v1/analytics/activity?period=all",
        headers=_auth_header(token_b1),
    )
    assert activity_b.status_code == 200
    for item in activity_b.json()["items"]:
        assert "isoa" not in (item.get("partner_name") or "").lower()


async def test_category_aggregation_and_abandoned_sessions(client: TestClient):
    from datetime import date
    from uuid import UUID

    token_a, _, user_a, _, couple_id = _create_couple_with_partner(client, "cats")
    async with _db_session_ctx() as db:
        cid = UUID(couple_id)
        uid = UUID(user_a)
        g1 = Game(
            couple_id=cid,
            title="Travel Night",
            description="Travel game",
            category="travel",
            game_date=date.today() - timedelta(days=2),
            status="ready",
            estimated_duration=6,
            generation_metadata={},
            questions=[
                GameQuestion(
                    question_text="Where next?",
                    question_type="truth",
                    options=[],
                    position=1,
                )
            ],
        )
        g2 = Game(
            couple_id=cid,
            title="Food Quiz",
            description="Food game",
            category="food",
            game_date=date.today() - timedelta(days=1),
            status="ready",
            estimated_duration=5,
            generation_metadata={},
            questions=[
                GameQuestion(
                    question_text="Best dish?",
                    question_type="truth",
                    options=[],
                    position=1,
                )
            ],
        )
        db.add_all([g1, g2])
        await db.flush()
        s1 = GameSession(
            game_id=g1.id,
            couple_id=cid,
            status="abandoned",
            started_at=datetime.now(UTC) - timedelta(minutes=5),
        )
        db.add(s1)
        await db.flush()
        db.add(SessionParticipant(session_id=s1.id, user_id=uid))
        await db.commit()

    resp = client.get("/api/v1/analytics/games?period=30d", headers=_auth_header(token_a))
    assert resp.status_code == 200
    data = resp.json()
    assert data["generated_count"] == 2
    assert data["abandoned_count"] == 1
    assert len(data["categories"]) == 2
    assert data["participation"]["solo_sessions"] == 1
