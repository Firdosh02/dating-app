from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_session
from app.main import app
from app.modules.calls import livekit, service
from app.modules.calls.models import Call, CallStatus


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, email: str, name: str) -> tuple[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "password123", "display_name": name},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"], resp.json()["user"]["id"]


def _couple_with_partner(client: TestClient, prefix: str) -> tuple[str, str, str, str, str]:
    ta, ua = _register(client, f"{prefix}_a@example.com", f"{prefix} A")
    tb, ub = _register(client, f"{prefix}_b@example.com", f"{prefix} B")
    cc = client.post("/api/v1/couples", json={"name": f"{prefix} Couple"}, headers=_hdr(ta))
    assert cc.status_code == 201, cc.text
    cid = cc.json()["id"]
    code = cc.json()["invite_code"]
    assert (
        client.post("/api/v1/couples/accept", json={"invite_code": code}, headers=_hdr(tb)).status_code
        == 200
    )
    return ta, tb, ua, ub, cid


@asynccontextmanager
async def _db_ctx():
    override = app.dependency_overrides[get_session]
    async for session in override():
        yield session


@pytest.fixture
def mock_livekit(monkeypatch):
    monkeypatch.setattr(livekit.settings, "livekit_url", "wss://livekit.test.local")
    monkeypatch.setattr(livekit.settings, "livekit_api_key", "devkey")
    monkeypatch.setattr(livekit.settings, "livekit_api_secret", "secret-that-is-long-enough-123456")
    monkeypatch.setattr(livekit.settings, "livekit_webhook_secret", "secret-that-is-long-enough-123456")
    delete_mock = AsyncMock()
    monkeypatch.setattr(livekit, "delete_room", delete_mock)
    return delete_mock


def test_call_auth_and_membership_guards(client: TestClient):
    assert client.post("/api/v1/calls", json={"call_type": "audio"}).status_code == 401
    assert client.get("/api/v1/calls/active").status_code == 401
    assert client.get("/api/v1/calls/history").status_code == 401

    solo_token, _ = _register(client, "nocouple@example.com", "Solo")
    assert client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(solo_token)).status_code == 404


def test_full_call_lifecycle_and_token_rules(client: TestClient, mock_livekit):
    ta, tb, ua, ub, _ = _couple_with_partner(client, "life")
    outsider_token, _ = _register(client, "outsider@example.com", "Outsider")

    # Initiate outgoing call
    create = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(ta))
    assert create.status_code == 201, create.text
    call = create.json()
    cid = call["id"]
    assert call["status"] == "ringing"
    assert call["caller_id"] == ua
    assert call["receiver_id"] == ub

    # Duplicate active call rejected (409)
    dup = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(tb))
    assert dup.status_code == 409

    # Token MUST NOT be issued while ringing
    assert client.post(f"/api/v1/calls/{cid}/token", headers=_hdr(ta)).status_code == 409
    assert client.post(f"/api/v1/calls/{cid}/token", headers=_hdr(tb)).status_code == 409

    # Outsider cannot view or act on the call
    assert client.get(f"/api/v1/calls/{cid}", headers=_hdr(outsider_token)).status_code == 403
    assert client.post(f"/api/v1/calls/{cid}/accept", headers=_hdr(outsider_token)).status_code == 403

    # Caller cannot accept their own call
    assert client.post(f"/api/v1/calls/{cid}/accept", headers=_hdr(ta)).status_code == 403

    # Receiver accepts
    acc = client.post(f"/api/v1/calls/{cid}/accept", headers=_hdr(tb))
    assert acc.status_code == 200, acc.text
    assert acc.json()["status"] == "accepted"
    assert acc.json()["accepted_at"] is not None

    # Idempotent accept returns 200
    assert client.post(f"/api/v1/calls/{cid}/accept", headers=_hdr(tb)).status_code == 200

    # Both participants can now get short-lived LiveKit tokens
    tok_a = client.post(f"/api/v1/calls/{cid}/token", headers=_hdr(ta))
    tok_b = client.post(f"/api/v1/calls/{cid}/token", headers=_hdr(tb))
    assert tok_a.status_code == 200, tok_a.text
    assert tok_b.status_code == 200, tok_b.text
    assert tok_a.json()["room_name"] == call["room_name"]
    assert tok_a.json()["livekit_url"] == "wss://livekit.test.local"
    assert "secret" not in tok_a.text.lower()
    assert client.post(f"/api/v1/calls/{cid}/token", headers=_hdr(outsider_token)).status_code == 403

    # End call
    end = client.post(f"/api/v1/calls/{cid}/end", headers=_hdr(ta))
    assert end.status_code == 200, end.text
    assert end.json()["status"] == "ended"
    assert end.json()["end_reason"] == "caller_ended"
    assert end.json()["duration_seconds"] is not None
    mock_livekit.assert_awaited_once_with(call["room_name"])

    # Token MUST NOT be issued after termination
    assert client.post(f"/api/v1/calls/{cid}/token", headers=_hdr(ta)).status_code == 409

    # History & analytics
    hist_a = client.get("/api/v1/calls/history?filter=outgoing&page=1&page_size=10", headers=_hdr(ta))
    assert hist_a.status_code == 200
    assert hist_a.json()["total"] == 1

    hist_b = client.get("/api/v1/calls/history?filter=incoming&page=1&page_size=10", headers=_hdr(tb))
    assert hist_b.status_code == 200
    assert hist_b.json()["total"] == 1

    analytics = client.get("/api/v1/calls/analytics", headers=_hdr(ta))
    assert analytics.status_code == 200
    assert analytics.json()["total_calls"] == 1
    assert analytics.json()["completed_calls"] == 1


def test_decline_and_cancel_flows(client: TestClient, mock_livekit):
    ta, tb, _, _, _ = _couple_with_partner(client, "dc")

    # Decline flow
    c1 = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(ta)).json()
    assert client.post(f"/api/v1/calls/{c1['id']}/decline", headers=_hdr(ta)).status_code == 403
    d1 = client.post(f"/api/v1/calls/{c1['id']}/decline", headers=_hdr(tb))
    assert d1.status_code == 200
    assert d1.json()["status"] == "declined"
    assert d1.json()["end_reason"] == "declined"
    assert client.post(f"/api/v1/calls/{c1['id']}/accept", headers=_hdr(tb)).status_code == 409

    # Cancel flow
    c2 = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(ta)).json()
    assert client.post(f"/api/v1/calls/{c2['id']}/cancel", headers=_hdr(tb)).status_code == 403
    x2 = client.post(f"/api/v1/calls/{c2['id']}/cancel", headers=_hdr(ta))
    assert x2.status_code == 200
    assert x2.json()["status"] == "cancelled"
    assert client.post(f"/api/v1/calls/{c2['id']}/accept", headers=_hdr(tb)).status_code == 409

    declined_hist = client.get("/api/v1/calls/history?filter=declined", headers=_hdr(ta))
    assert declined_hist.json()["total"] == 1


async def test_missed_call_timeout_recovery(client: TestClient, mock_livekit):
    ta, tb, _, _, _ = _couple_with_partner(client, "miss")
    c = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(ta)).json()

    async with _db_ctx() as db:
        row = await db.get(Call, UUID(c["id"]))
        assert row is not None
        row.created_at = datetime.now(UTC) - timedelta(seconds=120)
        await db.commit()
        expired = await service.expire_ringing_calls(db)
        assert expired == 1

    st = client.get(f"/api/v1/calls/{c['id']}/status", headers=_hdr(tb))
    assert st.status_code == 200
    assert st.json()["status"] == "missed"
    assert st.json()["end_reason"] == "missed"
    assert client.get("/api/v1/calls/active", headers=_hdr(ta)).json() is None


def test_webhook_signature_rejection_and_idempotency(client: TestClient, monkeypatch, mock_livekit):
    ta, tb, _, ub, _ = _couple_with_partner(client, "wh")
    c = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(ta)).json()
    client.post(f"/api/v1/calls/{c['id']}/accept", headers=_hdr(tb))

    # Unsigned webhook rejected
    bad = client.post("/api/v1/calls/webhook", content="{}", headers={"Content-Type": "application/json"})
    assert bad.status_code == 401

    # Mock verified webhook receiver for deterministic unit test
    events = [
        {"event_id": "ev-left-1", "event": "participant_left", "room_name": c["room_name"], "participant_identity": ub},
        {"event_id": "ev-left-1", "event": "participant_left", "room_name": c["room_name"], "participant_identity": ub},
        {"event_id": "ev-join-1", "event": "participant_joined", "room_name": c["room_name"], "participant_identity": ub},
        {"event_id": "ev-fin-1", "event": "room_finished", "room_name": c["room_name"], "participant_identity": None},
    ]
    idx = {"i": 0}

    def fake_verify(_body, _auth):
        ev = events[idx["i"]]
        idx["i"] += 1
        return ev

    monkeypatch.setattr(livekit, "verify_webhook", fake_verify)

    # participant_left does NOT end the call (grace period)
    r1 = client.post("/api/v1/calls/webhook", content="{}", headers={"Authorization": "Bearer sig"})
    assert r1.status_code == 200
    assert client.get(f"/api/v1/calls/{c['id']}/status", headers=_hdr(ta)).json()["status"] == CallStatus.ACCEPTED.value

    # Duplicate event ignored idempotently
    r_dup = client.post("/api/v1/calls/webhook", content="{}", headers={"Authorization": "Bearer sig"})
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicate"] is True

    # participant_joined clears disconnect (reconnected)
    r2 = client.post("/api/v1/calls/webhook", content="{}", headers={"Authorization": "Bearer sig"})
    assert r2.status_code == 200
    assert client.get(f"/api/v1/calls/{c['id']}/status", headers=_hdr(ta)).json()["status"] == CallStatus.ACCEPTED.value

    # room_finished ends the call
    r3 = client.post("/api/v1/calls/webhook", content="{}", headers={"Authorization": "Bearer sig"})
    assert r3.status_code == 200
    final = client.get(f"/api/v1/calls/{c['id']}/status", headers=_hdr(ta)).json()
    assert final["status"] == "ended"
    assert final["end_reason"] == "room_finished"


def test_call_websocket_auth_and_incoming_event(client: TestClient, mock_livekit):
    ta, tb, _, _, _ = _couple_with_partner(client, "ws")
    with client.websocket_connect(
        "/api/v1/ws/calls", subprotocols=["togetherai.v1", f"bearer.{tb}"]
    ) as ws_b:
        create = client.post("/api/v1/calls", json={"call_type": "audio"}, headers=_hdr(ta))
        assert create.status_code == 201
        msg = ws_b.receive_json()
        assert msg["event"] == "incoming_call"
        assert msg["payload"]["call_id"] == create.json()["id"]
        assert "token" not in msg["payload"]
