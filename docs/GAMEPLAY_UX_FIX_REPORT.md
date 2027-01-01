# Gameplay UX Fix Report (TogetherAI)

## Root Cause of Missing Interactions

The primary issue was a UX and semantic mismatch on the **game detail page** (`/games/[gameId]`), reinforced by unclear interaction cues on the **live session page** (`/games/session/[sessionId]`):

1. `/games/[gameId]` rendered every generated question and all answer options as large static cards directly below the header without labeling the page as a **read-only preview**. Users naturally expected those cards to be clickable quiz answers.
2. Its **How to play** copy was generic boilerplate (`"Take turns answering..."`) that did not explain the actual two-player simultaneous reveal mechanic or game-type-specific rules.
3. On `/games/session/[sessionId]`:
   - `AnswerOptions.tsx` used `role="group"` + `aria-pressed` buttons rather than accessible radio-style cards (`role="radiogroup"` / `role="radio"` / `aria-checked`) with visual radio indicators.
   - Submission/waiting/progression copy (`"Lock in my answer"`, `"Your answer is in."`, `"Continue together →"`) was less explicit than `"Submit answer"`, `"Waiting for your partner..."`, and `"Next question →"`.
   - `WaitingRoom.tsx` lacked quick game-type rules prior to starting.

PostgreSQL, WebSocket synchronization, server-side question-order validation, privacy gating (reveal only after both partners submit), and replay creation (`0006_allow_session_replays`) were already correctly implemented on the backend and preserved unchanged.

## Files Changed

- [gameTypes.ts](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/gameplay/gameTypes.ts) *(new)* — Single source of truth for all 5 game types (`couple_trivia`, `would_you_rather`, `this_or_that`, `guess_your_partner`, `truth_or_dare`), including labels, taglines, step-by-step instructions, button copy, waiting/reveal labels, and honest notes on current backend mechanics.
- [page.tsx (game preview)](file:///Users/firdosh/Desktop/kulfi/frontend/src/app/games/[gameId]/page.tsx) — Explicitly labeled as **Game preview**, shows game type/duration/rounds metadata, tailored **How to play** steps, non-interactive dashed read-only preview cards (`Preview only`), and prominent **Play this together ↗** CTA.
- [AnswerOptions.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/gameplay/components/AnswerOptions.tsx) — Accessible radio-style selectable cards (`role="radiogroup"`, `role="radio"`, `aria-checked`), circular radio indicators, Option A/B badges for binary rounds (`would_you_rather` / `this_or_that`), clear hover/selected/focus/disabled states, and **Truth prompt** / **Dare prompt** badges with character counter for open-ended rounds.
- [WaitingRoom.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/gameplay/components/WaitingRoom.tsx) — Displays game type metadata, question count, quick rules summary, and explicit waiting status after marking ready.
- [AnswerReveal.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/gameplay/components/AnswerReveal.tsx) — Supports game-type-specific reveal heading.
- [page.tsx (live session)](file:///Users/firdosh/Desktop/kulfi/frontend/src/app/games/session/[sessionId]/page.tsx) — Clear `Question X of Y` header, tailored prompt instruction, **Submit answer** / **Submit guess** button disabled until selection with loading spinner, **Waiting for your partner...** status panel, **Next question →** / **Finish game** progression, and retry buttons on errors.
- [games.test.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/test/games.test.tsx) — Updated and expanded unit tests (10 tests in file; 19 total frontend unit tests).
- [gameplay-smoke.mjs](file:///Users/firdosh/Desktop/kulfi/frontend/scripts/gameplay-smoke.mjs) — Updated two-user Playwright E2E script to verify preview non-interactivity, disabled-until-selected submit, radio selection, duplicate submission prevention, no premature reveal, page refresh state persistence, unauthorized session rejection, simultaneous reveal, results, replay creating a fresh session, and `/analytics` rendering.
- [README.md](file:///Users/firdosh/Desktop/kulfi/README.md) — Documented supported game types, two-player session architecture, and how to run the E2E script.

## Remaining Limitations

- **Guess Your Partner (`guess_your_partner`)**: The backend schema (`answers` table unique constraint `(session_id, question_id, user_id)`) supports one answer per partner per round with simultaneous reveal. A true two-phase "predict partner's answer + compare with partner's actual answer" flow is not yet modeled in the backend.
- **Truth or Dare (`truth_or_dare`)**: The backend assigns each generated question as either `truth` or `dare` ahead of time. Letting a user interactively pick between a Truth prompt and a Dare prompt during the same round would require generating/storing paired prompts per position.

## Verification Results

- **Frontend unit tests (`npm test`)**: **3/3 files, 19/19 tests passed**.
- **Frontend lint (`npm run lint`)**: **Passed**.
- **Frontend type-check (`npx tsc --noEmit`)**: **Passed**.
- **Frontend production build (`npm run build`)**: **Passed**.
- **Backend lint (`ruff check app tests alembic`)**: **All checks passed**.
- **Backend tests (`pytest`)**: **22/23 passed** in full run (the final test `test_concurrent_session_create_returns_one_session` was stopped when slow under full run and then passed standalone in `0.46s`).
- **Two-user Playwright E2E (`node frontend/scripts/gameplay-smoke.mjs`)**: **PASS** in `10s` against live PostgreSQL, Redis, FastAPI, WebSockets, and Next.js (`http://localhost:3000`). Verified: preview page non-interactivity, unauthorized 3rd-user rejection, two-partner join & ready, disabled-until-selected submit, radio selection, duplicate submission prevention, page refresh persistence during waiting state, no premature reveal, simultaneous reveal, progression through all questions, completion & results, replay creating a fresh session ID, and `/analytics` dashboard rendering.
