# TogetherAI Multi-Game Backend Report

## Status and scope

This change extends the existing FastAPI modular monolith. It keeps daily-game generation and the existing session APIs compatible while adding on-demand games and backend mechanics for the five supported game types. It does not add a separate service or replace the existing authentication/couple modules.

## Architecture changes

- `app.modules.games` now distinguishes `generation_type` (`daily` or `on_demand`) from `game_type` (`couple_trivia`, `would_you_rather`, `this_or_that`, `guess_your_partner`, `truth_or_dare`).
- Existing `app.modules.sessions` keeps PostgreSQL as the gameplay source of truth. Session participants have stable `joined_order` seats; those seats determine alternating Guess Your Partner roles and Truth or Dare turns.
- AI context continues through `app.ai.personalization`, `prompts`, and `generator`. It combines both anonymous partner interest sets, shared interests, recent game types, and recent generated question text. It never includes user names, emails, or answer records.
- Existing analytics aggregation now includes game-type and generation-mode counts and persisted Guess Your Partner / Truth or Dare summaries.

## Database changes

Alembic revision `0008_multi_game_platform`:

- Makes `games.game_date` nullable for on-demand games and keeps legacy rows marked `daily`.
- Adds `generation_type`, `game_type`, `idempotency_key`, and `generation_status` to `games`.
- Replaces the broad couple/date unique constraint with a partial unique index for daily rows only. A second partial unique index protects a couple's idempotency key.
- Adds JSONB `game_questions.content` for Truth/Dare prompt variants. The game read API deliberately omits this content.
- Adds persisted JSONB session results.
- Adds a stable participant seat order and uniqueness per session.

No existing game, answer, session, or user rows are deleted. The migration's downgrade restores the former daily uniqueness model; it will fail if on-demand rows with null dates remain, so do not downgrade after creating on-demand data without first exporting/removing that new data.

## API inventory

All paths use `/api/v1` and protected endpoints require a bearer token.

### Game discovery and generation

- `GET /games/types` returns IDs, names, and mechanic descriptions.
- `GET /games` lists the caller's active couple games, newest first (`limit`, `offset`).
- `GET /games/history` retains the existing optional `couple_id`, `limit`, and `offset` filters.
- `GET /games/daily` returns today's daily game; `couple_id` is optional and defaults to the caller's active couple.
- `POST /games/generate/daily` accepts `{ "couple_id": "<uuid>" }` and creates or returns the one daily game for that date.
- `POST /games/generate` accepts `{ "game_type": "<supported-id>" }` and requires an `Idempotency-Key` header (8–255 characters). A matching key/type returns the same stored game. Reusing the key for a different type returns `409`. The legacy `{ "couple_id": "<uuid>" }` body still invokes daily generation.
- `GET /games/{game_id}` is couple-authorized. Truth/Dare prompt variants are not returned by game discovery/detail.

### Session lifecycle and gameplay

- `POST /games/{game_id}/sessions` creates an active waiting session or returns the current waiting/active session. After completion, calling it creates a replay session.
- `GET /sessions/{session_id}` returns the caller-specific view and current `expected_action`.
- `POST /sessions/{session_id}/join`, `/start`, `/next`, and `/complete` retain existing lifecycle contracts.
- `POST /sessions/{session_id}/answers` takes `{ "question_id": "<uuid>", "answer": { ... } }`. Trivia, Would You Rather, and This or That use `{ "value": "<listed option>" }`. Guess Your Partner requires `{ "kind": "prediction"|"actual", "value": "<listed option>" }`, with the required role determined by seat and question number.
- `POST /sessions/{session_id}/truth-or-dare/select` takes `{ "choice": "truth"|"dare" }`; the selected prompt appears only in that actor's state response.
- `POST /sessions/{session_id}/truth-or-dare/respond` takes `{ "response": "..." }` after Truth selection.
- `POST /sessions/{session_id}/truth-or-dare/complete` takes `{ "completed": true }` after Dare selection.
- `POST /sessions/{session_id}/pass` takes `{ "reason": "optional text" }` and records a pass without a correctness score.
- `GET /sessions/{session_id}/results` returns completed answers and a persisted result summary.

### WebSocket

`/api/v1/ws/sessions/{session_id}` keeps the existing `togetherai.v1` plus `bearer.<token>` authentication subprotocols. New client events are `select_truth_dare`, `truth_response`, `dare_complete`, and `pass_prompt`. Existing start, answer, next, state, and heartbeat messages remain. Server events cover prompt reveal to the actor, partner selection/answer status, answer reveal, score update, completion, partner join/disconnect/reconnect, and state recovery. The process-local connection manager labels a returning socket `partner_reconnected`; if a reconnect lands on a different app instance, its first presence event may be `partner_joined`. Redis pub/sub remains best-effort; persisted PostgreSQL gameplay state is authoritative.

### Analytics

`GET /analytics/games` now reports `games_by_type`, `generation_modes`, `guess_prediction_accuracy_percent`, `truth_or_dare_completed_prompts`, and `truth_or_dare_passed_prompts` alongside the pre-existing analytics fields. No raw response text is included in these aggregates.

## Game rules and results

- **Couple Trivia:** Both partners answer the same current question. Neither answer is returned until both are recorded. Results contain comparison and matching-answer counts.
- **Would You Rather:** Exactly two generated options; both partner choices are validated and revealed together. Results report matches and match percentage.
- **This or That:** Exactly two preference options; both independently choose and see match results after both submit.
- **Guess Your Partner:** Seats alternate predictor/answerer per question. Only the expected `prediction` or `actual` record is accepted. Both records remain hidden until the round has both. Results persist correct predictions, accuracy, total score, and per-predictor stats.
- **Truth or Dare:** Seats alternate turns. A player chooses a type, receives its prompt privately, and submits a Truth response, marks a Dare complete, or passes. Results count completed and passed turns and do not invent correctness points.

All five game types have distinct question types and service-side action validation. The stored game itself can be replayed through a new session.

## AI generation, fallback, and privacy

- OpenAI uses structured Pydantic output; validators enforce 5–10 questions, allowed categories/question types, nonempty options, two-choice constraints where required, and both Truth/Dare prompt variants.
- The provider has a 20-second timeout and two attempts. Provider errors and malformed output fall back to deterministic locally generated questions; no API key is needed for normal game generation.
- Fallback questions rotate across a deterministic 10-question template bank based on couple history, so a second game of the same type is not a copy of the first set.
- The prompt contains both partners' interest slugs, shared interests, recent types, and a small set of previous generated prompts. It excludes names, email addresses, IDs, and stored answers.
- The game detail API hides the Truth/Dare prompt variants until the active player selects one. Guess predictions and all other private answers remain hidden until their reveal boundary. Analytics stores aggregate counts and event metadata, not answer text.

## Security and persistence

- Generation and session actions resolve an active couple membership and restrict session reads and writes to active members.
- Database partial unique indexes are the final guard for daily uniqueness and idempotency. On an integrity collision, the service loads and returns the matching stored game.
- Answer uniqueness remains `(session_id, question_id, user_id)`. Session updates use row locks and state checks before writing.
- Session results and answers are persisted so reconnects and page refreshes recover the authoritative state.

## Test and verification results

Executed from `backend`:

- `.venv/bin/python -m pytest -q` — **29 passed** (SQLite-backed API/integration tests; the suite includes two-account generation, role/privacy checks, Truth/Dare actions, score results, idempotency, daily independence, preference-game matching, WebSocket state recovery, and legacy tests).
- `.venv/bin/ruff check app tests alembic` — **passed**.
- `.venv/bin/alembic upgrade head --sql` — **passed**, rendering the PostgreSQL migration chain through `0008_multi_game_platform`.

No paid OpenAI request was made. The test fixture uses SQLite, not PostgreSQL. The environment did not provide a verified PostgreSQL service for live migration execution or PostgreSQL race tests; production constraint behavior is defined in the migration but still needs a live PostgreSQL integration run. Redis was unavailable during tests, so the existing manager correctly used process-local WebSocket fanout.

## Remaining limitations

- The frontend still needs to consume the new on-demand selector and specialized Guess Your Partner / Truth or Dare endpoint contracts. This report describes the backend contract so that frontend integration can proceed without assuming the old shared-answer mechanic.
- Request idempotency is guaranteed when the client reuses the same `Idempotency-Key`; two clicks with two different keys intentionally mean two different requested games.
- Concurrency was protected with database unique indexes and transactional collision handling, but was not stress-tested against PostgreSQL in this environment.
- Cross-instance WebSocket presence/reconnect labeling is not persisted in Redis; a socket reconnecting on a different app instance can be labeled as a join.
- Daily date selection still uses the server's current date; couple-local timezone configuration is not present in the existing schema.
