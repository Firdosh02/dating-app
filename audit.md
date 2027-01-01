# TogetherAI Coverage Audit

Updated 2026-12-29. This audit records the implemented product flows, supporting modules, tests, and verification limits in the current workspace. “Implemented” describes code present in the repository; “verified” describes checks that were actually run.

## Coverage summary

| Area | Status | Implemented coverage |
| --- | --- | --- |
| Project foundation | Implemented | Modular monolith, independent `backend/` and `frontend/` applications, FastAPI, Next.js App Router, SQLAlchemy async, Alembic, Pydantic, Docker Compose PostgreSQL/Redis, configuration through environment variables, and health endpoints. |
| Authentication | Implemented and tested | Registration/login, Argon2 password hashing, JWT bearer access tokens, protected route dependency, active-user validation, normalized email and case-insensitive uniqueness. |
| User profile and interests | Implemented and tested | Read and update current profile; replace supported interest selections: travel, food, movies, music, adventure, photography, sports. |
| Couple management | Implemented and tested | Create couple, generate/retrieve invite code, accept invitation, read couple and members. Transactions, row locking, uniqueness, and PostgreSQL safeguards enforce at most two active members and prevent duplicate active membership. |
| Daily and on-demand games | Implemented; generation and idempotency tested | One daily game per couple/date plus unlimited on-demand games of all five types, request idempotency, structured output validation, retry handling, deterministic fallback, persistence, discovery/history/detail APIs. Personalization includes both partners' interests, shared interests, recent game types and previous generated prompts. |
| Game-specific sessions | Implemented; two-account workflows tested | Couple Trivia, Would You Rather, This or That, Guess Your Partner predictor/actual roles and scoring, Truth or Dare dynamic prompt choice/response/dare completion/pass. State privacy, persisted results, stable participant seats, replay, authorization and active-session uniqueness are covered. |
| Real-time gameplay UI | Implemented for existing shared-answer flow; new mode controls pending | The frontend handles waiting room, presence, readiness, shared-answer rounds, reveal, next, completion, results and reconnect. The on-demand picker, predictor/actual roles, and dynamic Truth/Dare controls remain frontend work. |
| WebSocket transport | Implemented; existing and specialized event paths tested | JWT bearer subprotocol authentication, Pydantic-validated events, join/disconnect/reconnect, answer/progress, Truth/Dare selection and actor-only prompt reveal, waiting, score/completion, heartbeat, and state recovery. |
| Analytics | Implemented and tested | Existing couple-scoped endpoints now include games by type and generation mode, Guess Your Partner accuracy, and Truth or Dare completed/passed counts without answer text. |
| Replay | Implemented and tested | After a session is completed, the same daily game can start in a new session. A partial unique index permits only one waiting/active session per game/couple while preserving completed session records. |
| Documentation | Implemented | README documents multi-game APIs and mechanics; `docs/MULTI_GAME_BACKEND_REPORT.md` records architecture, schema, API contracts, privacy, checks, and limitations. |

## User flows covered

### Account and couple setup

1. A person registers or logs in and receives a JWT access token.
2. The frontend stores the token in browser `sessionStorage` and sends it as a bearer token for HTTP API requests.
3. The person chooses supported interests and can later update their profile and interests.
4. The first partner creates a couple and receives an invitation code.
5. The second partner registers/logs in and accepts that code.
6. Both partners can read the couple and its active members. A third active member is rejected.

### Daily game generation and discovery

1. Daily generation uses `POST /games/generate/daily`; repeat requests return today's saved game.
2. On-demand generation uses `POST /games/generate` with a `game_type` and required `Idempotency-Key`. Repeated keys return the stored game; separate keys allow multiple games of the same type.
3. The backend uses both partners' interest sets, shared interests, recent game types and recent generated prompts, then validates structured AI output.
4. Daily-only and request-key partial unique indexes protect concurrent inserts.
5. Deterministic fallback remains available without an OpenAI key or after handled provider/validation failures.
6. `/games/types`, `/games`, `/games/history`, `/games/daily` and `/games/{game_id}` provide discovery and retrieval.

Implemented game categories: Would You Rather, Couple Trivia, Guess Your Partner, Truth or Dare, and This or That. Generated questions include question types and options where appropriate.

Personalization uses both individual and combined/shared interests, prior game types and generated question prompts, and reduces priority for recently repeated categories. **Previous submitted answers and interaction-event content are not used as LLM personalization inputs.** Private partner answers are not included in generation context.

### Two-partner gameplay

1. A partner opens game details and creates or retrieves the active session.
2. The second partner opens that same couple’s daily game and joins the same session.
3. Both authenticated clients enter the waiting room and mark ready. The session becomes active when both are ready.
4. Trivia and preference games require both independent answers; neither partner receives the other's answer before both submit.
5. Guess Your Partner alternates prediction and actual-answer roles by stable participant seat and question number; neither record is revealed early.
6. Truth or Dare alternates player turns, returns the selected prompt only to that actor, and records response, dare completion or pass without correctness scoring.
7. Results are persisted on completion. Replaying creates a fresh session and preserves the prior session.
8. Reconnect reads PostgreSQL-authoritative state. The active-session partial index prevents parallel active sessions for the same couple/game.

The backend’s two-user REST and WebSocket flow is covered by isolated tests. A complete two-browser frontend run against a live PostgreSQL-backed stack has **not** been verified.

### Analytics

Gameplay lifecycle events record session creation/join, readiness/start, answer submission (question position only), question changes, and completion. Answer text is not written into interaction metadata. Authenticated analytics endpoints expose overview, couple, game-category, and activity data with date filters; activity supports pagination. The frontend provides date filters, overview metrics, chart, category breakdown, activity timeline, loading/error/empty states, and pagination.

## API inventory

All HTTP APIs below are under `/api/v1` and use the existing bearer-token dependency unless marked public.

| Method | Path | Flow |
| --- | --- | --- |
| `POST` | `/auth/register` | Register and return access token/profile (public). |
| `POST` | `/auth/login` | Authenticate and return access token/profile (public). |
| `GET` | `/users/me` | Read current profile and interests. |
| `PATCH` | `/users/me` | Update profile. |
| `PUT` | `/users/interests` | Replace selected interests. |
| `POST` | `/couples` | Create couple and add current user. |
| `POST` | `/couples/invite` | Retrieve active couple invitation code. |
| `POST` | `/couples/accept` | Accept invitation. |
| `GET` | `/couples/me` | Read active couple and members. |
| `GET` | `/games/types` | Discover game type IDs and mechanics. |
| `GET` | `/games` | List active-couple games. |
| `POST` | `/games/generate` | Generate on-demand using game type and idempotency key; legacy couple-id request remains daily. |
| `POST` | `/games/generate/daily` | Generate or retrieve today's daily game. |
| `GET` | `/games/daily` | Retrieve today’s game. |
| `GET` | `/games/{game_id}` | Retrieve game details/questions. |
| `GET` | `/games/history` | Paginated game history. |
| `POST` | `/games/{game_id}/sessions` | Create or retrieve a waiting/active session. |
| `GET` | `/sessions/{session_id}` | Read persisted state for an active couple member. |
| `POST` | `/sessions/{session_id}/join` | Join as one of the couple’s two active members. |
| `POST` | `/sessions/{session_id}/start` | Mark ready; start after both are ready. |
| `POST` | `/sessions/{session_id}/answers` | Persist an authenticated user’s current-question answer. |
| `POST` | `/sessions/{session_id}/truth-or-dare/select` | Choose and privately receive a Truth/Dare prompt. |
| `POST` | `/sessions/{session_id}/truth-or-dare/respond` | Submit a Truth response. |
| `POST` | `/sessions/{session_id}/truth-or-dare/complete` | Mark a Dare complete. |
| `POST` | `/sessions/{session_id}/pass` | Pass the current Truth/Dare prompt. |
| `POST` | `/sessions/{session_id}/next` | Advance after both have answered; completes at the end. |
| `POST` | `/sessions/{session_id}/complete` | Complete only when final-question answer conditions are met. |
| `GET` | `/sessions/{session_id}/results` | Retrieve completed session answers/results. |
| `GET` | `/analytics/overview` | Overview metrics with optional date range. |
| `GET` | `/analytics/couple` | Couple engagement metrics. |
| `GET` | `/analytics/games` | Game/category analytics. |
| `GET` | `/analytics/activity` | Paginated activity timeline with optional date range. |
| `WS` | `/ws/sessions/{session_id}` | Authenticated real-time session events; JWT is sent as `bearer.<JWT>` WebSocket subprotocol, not as a URL query parameter. |

Swagger/OpenAPI is served by FastAPI at `/docs` when the API is running.

## Persistence and reliability

- UUID primary keys, timestamps, foreign keys, indexes, uniqueness constraints, and JSONB-compatible columns are used for the domain records.
- Couple membership capacity is protected by a PostgreSQL trigger and service transaction/locking; duplicate active membership is constrained.
- Daily game uniqueness is enforced by couple/date only for daily games; on-demand requests use a per-couple idempotency key index. Session uniqueness is enforced for active states with a partial unique index. Answers are unique per session/question/user.
- Participant seats use a unique `(session_id, joined_order)` constraint for stable alternating game roles.
- Participant readiness and answers are persisted; reconnect recovery does not depend on Redis being the source of gameplay state.
- Redis pub/sub is best-effort broadcast fanout. It falls back to process-local WebSocket broadcast when unavailable. Cross-instance presence expiry/recovery and reconnecting Redis after startup failure are not implemented/tested.
- WebSocket identity comes from the JWT in the negotiated subprotocol. The frontend does not put the token in its WebSocket URL or log it.
- Alembic revision `0008_multi_game_platform` adds generation mode/type/idempotency, private Truth/Dare prompt JSON, persisted results, and stable participant seats.

## Automated checks and observed results

Latest recorded automated results:

- Backend: `.venv/bin/python -m pytest -q` — **29 passed**.
- Backend: `ruff check app tests alembic` — **passed**.
- Backend migrations: `.venv/bin/alembic upgrade head --sql` — **passed** through single head `0008_multi_game_platform`.
- Frontend: `npm test` — **18 passed** across gameplay/game, analytics, and WebSocket-client suites.
- Frontend: `npm run lint` — **passed**.
- Frontend: `npx tsc --noEmit` — **passed**.
- Frontend: `npm run build` — **passed**, including the analytics, game detail, session, and results routes.
- `node --check scripts/gameplay-smoke.mjs` — **passed**.

Coverage includes account/couple journeys, mocked structured response and fallback, daily/on-demand separation, idempotency-key reuse/type mismatch, all five generation types, preference matching, Guess Your Partner role validation/privacy/accuracy, Truth/Dare turn ownership/private prompts/response/completion/pass, session replay, legacy WebSocket paths, and analytics privacy/filter/pagination/isolation. Concurrent generation is protected by database constraints but has not been stress-tested against PostgreSQL. Frontend tests cover route/UI states and the reconnecting WebSocket client with mocked browser sockets.

## Not yet verified or implemented

- `npm run test:e2e:gameplay` was not run in this backend-focused task. New on-demand and game-specific controls are not wired into the frontend yet.
- Migrations were rendered as offline PostgreSQL SQL. Live upgrade against a fresh PostgreSQL database was blocked because Docker daemon socket access was denied; no existing database was changed.
- No paid OpenAI request was made. Provider error/invalid-output fallback is implemented, but dedicated mocked tests for every failure variant and PostgreSQL concurrency stress tests remain gaps.
- Redis cross-instance broadcast behavior has not been integration-tested. Presence is process-local; Redis presence TTL/recovery is not implemented.
- Celery is in the foundation/dependency set, but no production worker workflow is part of the verified gameplay path.
- Previous submitted answers remain intentionally excluded from AI prompt context for privacy.

## Run locally

```bash
docker compose up -d postgres redis
cd backend
source .venv/bin/activate
alembic upgrade head
pytest
ruff check app tests alembic
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

For the two-player browser smoke flow, with PostgreSQL, Redis, API, and frontend running:

```bash
cd frontend
npm run test:e2e:gameplay
```
