# TogetherAI LiveKit Voice Calling Backend Report

## Overview

Implemented a production-oriented 1:1 audio calling backend in `backend/app/modules/calls/` using the official `livekit-api` Python SDK, PostgreSQL (authoritative state), Redis pub/sub (cross-instance signaling), and the existing JWT/WebSocket subprotocol convention (`togetherai.v1` + `bearer.<token>`). Existing auth, couple, game, session, and analytics logic was left untouched.

## Architecture & Module Structure

- [models.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/models.py) — `Call` and `CallWebhookEvent` SQLAlchemy 2 async models, `CallStatus`, and `CallEndReason` enums.
- [schemas.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/schemas.py) — Pydantic request/response schemas.
- [permissions.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/permissions.py) — Active couple membership resolution and participant/caller/receiver authorization guards.
- [livekit.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/livekit.py) — Official `livekit-api` integration: short-lived audio-only JWT generation, room deletion cleanup, and webhook signature verification.
- [repository.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/repository.py) — Async SQLAlchemy queries, `FOR UPDATE` locking, paginated call history, analytics aggregation, and webhook idempotency log.
- [ws.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/ws.py) — User-scoped `CallConnectionManager` with Redis pub/sub (`togetherai:call-events`) fanout. Never sends raw audio or LiveKit access tokens.
- [service.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/service.py) — Complete call lifecycle, atomic state transitions, ring timeout recovery, rate limiting (`5` outgoing calls/min/caller), webhook handling with reconnection grace period, history, and analytics.
- [router.py](file:///Users/firdosh/Desktop/kulfi/backend/app/modules/calls/router.py) — `/api/v1/calls` HTTP routes and `/api/v1/ws/calls` WebSocket route.
- [0009_livekit_voice_calls.py](file:///Users/firdosh/Desktop/kulfi/backend/alembic/versions/0009_livekit_voice_calls.py) — Alembic migration revising `0008_multi_game_platform`.

## Database Schema

- **`calls`**: UUID PK, `couple_id`, `caller_id`, `receiver_id`, unique `room_name`, `call_type` (`'audio'`), `status` (`ringing|accepted|declined|cancelled|missed|ended|failed`), `accepted_at`, `ended_at`, `duration_seconds`, `end_reason` (`caller_ended|receiver_ended|missed|declined|connection_failure|room_finished|system_timeout`), `last_state_update`, `metadata` (JSONB), `created_at`, `updated_at`.
  - Check constraints enforce valid statuses, end reasons, `'audio'` type, and `caller_id <> receiver_id`.
  - Partial unique index `uq_calls_active_couple` on `(couple_id) WHERE status IN ('ringing', 'accepted')` guarantees at most one active/ringing call per couple.
  - Composite indexes: `(couple_id, created_at)`, `(caller_id, created_at)`, `(receiver_id, created_at)`, `(status, created_at)`.
- **`call_webhook_events`**: unique `event_id`, nullable FK `call_id`, `event_type`, `room_name`, timestamps (guarantees idempotent webhook processing).

## API Contracts (`/api/v1/calls`)

All endpoints except `/webhook` require `Authorization: Bearer <jwt>`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/calls` | Create outgoing call (`{ "call_type": "audio", "metadata": {} }`). Returns `201 CallRead`. Rejects busy/active (`409`), no couple/partner (`404`/`409`), rate limit (`429`). |
| `GET` | `/calls/active` | Return current ringing/accepted `CallRead` or `null` (expires stale ringing calls first). |
| `GET` | `/calls/history` | Paginated `CallHistoryResponse` (`filter=all\|incoming\|outgoing\|missed\|declined`, `start_date`, `end_date`, `page`, `page_size`). |
| `GET` | `/calls/analytics` | Couple-scoped `CallAnalyticsSummary` (`total_calls`, `completed_calls`, `missed_calls`, `declined_calls`, `average_call_duration_seconds`). |
| `POST` | `/calls/webhook` | LiveKit webhook receiver (validates `Authorization` header with `TokenVerifier`/`WebhookReceiver`). Handles `participant_joined`, `participant_left` (grace period), and `room_finished`. |
| `GET` | `/calls/{call_id}` | Authorized `CallRead` (participants only). |
| `GET` | `/calls/{call_id}/status` | Authoritative `CallStatusResponse`. |
| `POST` | `/calls/{call_id}/accept` | Receiver only. Atomic `ringing -> accepted`. |
| `POST` | `/calls/{call_id}/decline` | Receiver only. Atomic `ringing -> declined`. |
| `POST` | `/calls/{call_id}/cancel` | Caller only. Atomic `ringing -> cancelled`. |
| `POST` | `/calls/{call_id}/end` | Either participant. Atomic `accepted -> ended`, computes `duration_seconds`, deletes LiveKit room best-effort. |
| `POST` | `/calls/{call_id}/token` | Participants only, **only when `status == "accepted"`**. Returns `{ call_id, livekit_url, room_name, token, expires_at }`. |

## WebSocket Signaling (`/api/v1/ws/calls`)

Authenticates via subprotocols `["togetherai.v1", "bearer.<access_token>"]`. Emits:
`incoming_call`, `outgoing_call_started`, `call_accepted`, `call_declined`, `call_cancelled`, `call_missed`, `call_ended`, `call_state_updated`, `partner_busy`, `call_reconnecting`, `call_reconnected`.

No LiveKit access tokens or raw audio are ever sent through this WebSocket.

## Environment Variables

```env
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
LIVEKIT_WEBHOOK_SECRET=
LIVEKIT_TOKEN_TTL_SECONDS=900
CALL_RING_TIMEOUT_SECONDS=30
CALL_RECONNECT_GRACE_SECONDS=30
```

## Security Decisions

- LiveKit API secrets and webhook secrets remain strictly backend-only.
- LiveKit participant tokens are short-lived (`900s` default) and scoped to one persisted room name with `room_join=True, can_publish=True, can_subscribe=True, can_publish_data=False, room_admin=False, room_create=False, room_list=False, room_record=False`.
- Tokens cannot be generated while `ringing` or after a call ends/declines/cancels/misses.
- Webhooks reject missing or invalid signatures with `401` and deduplicate via `call_webhook_events.event_id`.
- No call recording or audio storage is performed.

## Test & Verification Results

- `backend/.venv/bin/ruff check app tests alembic`: **All checks passed!**
- `backend/.venv/bin/alembic heads`: **`0009_livekit_voice_calls (head)`**
- `backend/.venv/bin/alembic upgrade head` (live PostgreSQL `5433`): **Succeeded** (`0008_multi_game_platform -> 0009_livekit_voice_calls`).
- `backend/.venv/bin/pytest tests/test_calls.py -vv`: **6 passed** (auth/couple guards, full lifecycle + token gating + analytics/history, decline/cancel, timeout recovery, webhook signature rejection + idempotency + reconnect grace period, WebSocket `incoming_call` delivery without tokens).
- Backend regression tests (`test_health`, `test_auth_users_couples`, `test_game_generation`, `test_analytics`, `test_sessions`): **23 passed**.

## Remaining Limitations

- Live media connectivity against a running LiveKit server / LiveKit Cloud was **not** executed (LiveKit SDK calls were mocked in automated tests; credentials are not yet configured in `.env`).
- Ring-timeout recovery uses both on-read expiration and an app-lifespan background sweeper reading PostgreSQL (so timeouts recover after restart). For high-scale multi-worker deployments, consider moving the sweep to Celery beat.
- Frontend voice calling UI (`livekit-client`) is intentionally deferred until LiveKit credentials/frontend work begins.
