# TogetherAI – AI Couple Game Engine

TogetherAI is a personalized couple game platform for partners who want to play together in person or remotely. It uses a FastAPI modular monolith, PostgreSQL, Redis-backed WebSocket fanout, a Next.js App Router frontend, and an optional OpenAI structured-output provider with deterministic fallback games.

## Architecture

`backend/app` is a single FastAPI application organized by domain. `api` contains versioned HTTP routes, `core` owns settings and shared infrastructure, and `modules` groups domain code such as users, couples, and games. Each domain can grow its own `models`, `schemas`, `repositories`, and `service` files without becoming a separate deployable service. `workers` is reserved for Celery tasks; `ai` for OpenAI integration; and `websocket` for real-time play.

`frontend` is an independent Next.js application. Its `src/app` uses the App Router, with shared UI in `components`, domain UI in `features`, and reusable client code in `lib`, `hooks`, and `types`.

## Data model

All primary identifiers are UUIDs and persisted entities include timestamps. Alembic migrations are in `backend/alembic/versions`.

- `users` owns accounts and user profile data.
- `couples` represents a shared relationship; `couple_members` links users to couples with membership status and joined/left timestamps. Enforce one active membership per user/couple and no more than two active members per couple in the service transaction (and, if needed, a PostgreSQL trigger; a simple check constraint cannot count sibling rows).
- `interests` is a catalog; `user_interests` joins users and interests with a unique `(user_id, interest_id)` constraint.
- `games` stores daily or on-demand generation mode, selected game type, metadata, and ordered questions. A partial unique index enforces one daily game per couple/date, while another unique index enforces on-demand request idempotency per couple.
- `game_sessions` supports repeated sessions for the same game, participant seats/readiness, lifecycle state, and persisted result summaries.
- `answers` stores one private answer per session/question/user as JSONB. Guess predictions, actual answers, and Truth or Dare actions have typed `kind` values.
- `interaction_events` records session/user events with indexed foreign keys, event type, timestamp, and JSONB payload.

Add indexes for foreign keys and common filters (active membership, session date/status, and event time). Alembic is configured to discover model metadata when the first models are added.

## Authentication and couple APIs

All routes below use JSON. Registration and login return a bearer access token; send it on protected calls as `Authorization: Bearer <access_token>`. Passwords are stored as Argon2 hashes. Email addresses are normalized to lowercase and protected by a case-insensitive unique index. Domain errors return FastAPI's standard JSON `detail` field.

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public | Create an account and return its token |
| `POST` | `/api/v1/auth/login` | Public | Authenticate and return a token |
| `GET` | `/api/v1/users/me` | Bearer | Read the current profile and interests |
| `PATCH` | `/api/v1/users/me` | Bearer | Update `display_name` |
| `PUT` | `/api/v1/users/interests` | Bearer | Replace selected interest slugs |
| `POST` | `/api/v1/couples` | Bearer | Create a couple and become its first member |
| `POST` | `/api/v1/couples/invite` | Bearer | Retrieve the active couple's invite code |
| `POST` | `/api/v1/couples/accept` | Bearer | Join by `invite_code` |
| `GET` | `/api/v1/couples/me` | Bearer | Read couple details and active members |

The supported interest slugs are `travel`, `food`, `movies`, `music`, `adventure`, `photography`, and `sports`. Swagger documents the request and response schemas at `/docs`. Couple creation adds the creator as member one. Invitation acceptance locks the couple row inside a transaction before checking capacity. Database unique indexes prevent duplicate user membership and case-insensitive duplicate accounts, and a PostgreSQL trigger guards the two-active-member limit on inserts and reactivations.

## Requirements

- Python 3.12+
- Node.js 20+
- Docker with Docker Compose

## Run locally

1. Copy `.env.example` to `.env` and set a private `SECRET_KEY`.
2. Start the local data services:

   ```bash
   docker compose up -d postgres redis
   ```

   If host port `5432` is already in use, set `POSTGRES_PORT=5433` in `.env` and update `DATABASE_URL` to use port `5433`.

3. Start the API (from `backend`):

   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -e '.[dev]'
   uvicorn app.main:app --reload
   ```

4. Start the web app in another terminal (from `frontend`):

   ```bash
   npm install
   npm run dev
   ```

Open `http://localhost:3000`, API docs at `http://localhost:8000/docs`, and health at `http://localhost:8000/health` or `/api/v1/health`.

## Migrations and checks

Run these from `backend` with the virtual environment active:

```bash
alembic upgrade head
pytest
```

The schema is versioned through `0008_multi_game_platform`. Review generated SQL before creating or applying future migrations.

For a production deployment, use managed secrets and database services, replace all example credentials, and configure HTTPS and allowed origins.

## Supported Game Types & How to Play

1. **Couple Trivia**: Partners independently select an answer to the same question. The backend withholds both answers until both submit.
2. **Would You Rather** and **This or That**: Partners independently pick one of two options; completed rounds expose the comparison and match summary.
3. **Guess Your Partner**: Participant seats alternate predictor and actual-answer roles by question. The role-specific answer is validated and remains hidden until both submit; completed results persist prediction accuracy and score.
4. **Truth or Dare**: Participant seats alternate turns. The active player selects Truth or Dare and receives that prompt privately, then submits a Truth response, marks a Dare done, or passes. These rounds do not receive a correctness score.

The backend APIs are the source of truth for these mechanics. The existing frontend gameplay surface predates this expanded game-type contract and must be updated to consume the endpoints below before the new on-demand and specialized controls are available in the UI.

## Multi-game API

All paths below are prefixed with `/api/v1`; protected calls require `Authorization: Bearer <access_token>`.

| Method | Path | Contract |
| --- | --- | --- |
| `GET` | `/games/types` | Return supported game type IDs and mechanics descriptions. |
| `GET` | `/games` | List the current user's couple games, newest first; supports `limit` and `offset`. |
| `GET` | `/games/history` | Same list, optionally scoped with `couple_id`. |
| `GET` | `/games/daily` | Get today's daily game; accepts optional `couple_id`. |
| `POST` | `/games/generate/daily` | Body `{ "couple_id": "<uuid>" }`; idempotently create/get today's daily game. |
| `POST` | `/games/generate` | On-demand body `{ "game_type": "this_or_that" }` plus required `Idempotency-Key` header. Repeating the same key and type returns the stored game. Legacy `{ "couple_id": "<uuid>" }` still requests the daily game. |
| `GET` | `/games/{game_id}` | Read a game. Truth/Dare prompts are withheld from this response until the active player selects one. |
| `POST` | `/games/{game_id}/sessions` | Create or return the active session; after completion a new call creates a replay session. |
| `GET` | `/sessions/{session_id}` | Return actor-specific state, including the active role and only that actor's selected Truth/Dare prompt. |
| `POST` | `/sessions/{session_id}/join` | Join as the couple's other participant. |
| `POST` | `/sessions/{session_id}/start` | Mark the caller ready; starts when both seats are ready. |
| `POST` | `/sessions/{session_id}/answers` | Body `{ "question_id": "<uuid>", "answer": { ... } }`; normal games use `{ "value": "option" }`; Guess Your Partner uses `{ "kind": "prediction"|"actual", "value": "option" }`. |
| `POST` | `/sessions/{session_id}/truth-or-dare/select` | Body `{ "choice": "truth"|"dare" }`; prompt is returned only to the active player. |
| `POST` | `/sessions/{session_id}/truth-or-dare/respond` | Body `{ "response": "..." }`; completes a selected Truth. |
| `POST` | `/sessions/{session_id}/truth-or-dare/complete` | Body `{ "completed": true }`; marks a selected Dare done. |
| `POST` | `/sessions/{session_id}/pass` | Body `{ "reason": "optional" }`; passes the active Truth/Dare turn. |
| `POST` | `/sessions/{session_id}/next` | Progress after the required answers/action for the current round. Final progression completes the session and persists results. |
| `GET` | `/sessions/{session_id}/results` | Return completed session answers and persisted score/participation summary. |
| `GET` | `/analytics/games` | Existing analytics plus generation mode/type counts, Guess Your Partner accuracy, and Truth/Dare participation totals. |

The authenticated WebSocket is `/api/v1/ws/sessions/{session_id}`. It accepts the `togetherai.v1` and `bearer.<token>` subprotocols. In addition to existing join/readiness/answer/advance events, clients may send `select_truth_dare`, `truth_response`, `dare_complete`, and `pass_prompt`. The server emits prompt-revealed, partner-selection, waiting, answer-reveal, score, completion, and join/disconnect/reconnect presence events. A reconnect reauthorizes and restores persisted session state. PostgreSQL is authoritative; Redis pub/sub is best-effort cross-instance fanout.

## Two-Player Session Flow

1. Opening `/games/[gameId]` displays a **read-only game preview** with game type, duration, number of questions, and step-by-step **How to play** instructions.
2. Clicking **Play this together** calls `POST /api/v1/games/{game_id}/sessions` (returning the active/waiting session if one exists, or creating a new session for a fresh replay) and navigates to `/games/session/[sessionId]`.
3. Both partners join over authenticated WebSocket (`togetherai.v1` + `bearer.<token>`) and mark themselves **I’m ready to play**. When both are ready, the backend transitions the session to `active` and broadcasts `game_started`.
4. One question is displayed at a time. The backend validates the game-specific role and action and does not return private answers before the reveal condition.
5. **Next question** advances through persisted state. Results remain available after refresh or reconnect and replay creates a new session for the same stored game.

## Running Gameplay E2E Tests

With PostgreSQL, Redis, the FastAPI backend (`http://127.0.0.1:8000`), and the Next.js frontend (`http://localhost:3000`) running:

```bash
cd frontend
node scripts/gameplay-smoke.mjs
```

Set `TOGETHERAI_FRONTEND_URL` or `CHROME_PATH` if using a custom URL or Chromium binary.

## LiveKit Voice Calling Configuration (Backend)

One-to-one audio calls use the official `livekit-api` Python SDK under `backend/app/modules/calls/`. Audio travels strictly through LiveKit WebRTC—never through FastAPI or application WebSockets.

Add these environment variables to `.env` (see `.env.example`):

```env
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your-api-key
LIVEKIT_API_SECRET=your-api-secret
LIVEKIT_WEBHOOK_SECRET=your-webhook-secret
LIVEKIT_TOKEN_TTL_SECONDS=900
CALL_RING_TIMEOUT_SECONDS=30
CALL_RECONNECT_GRACE_SECONDS=30
```

Configure your LiveKit server or Cloud project to send webhooks (`participant_joined`, `participant_left`, `room_finished`) to `POST /api/v1/calls/webhook`. Never expose `LIVEKIT_API_SECRET` or `LIVEKIT_WEBHOOK_SECRET` to the frontend.

No extra frontend environment variables are required for voice calling: the Next.js frontend uses `livekit-client` inside a persistent root `CallProvider` and fetches `livekit_url` + short-lived tokens from `POST /api/v1/calls/{call_id}/token`. Visit `/calls` for call history and analytics.


thank you