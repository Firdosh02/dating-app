# TogetherAI LiveKit Voice Calling Frontend Report

## Overview

Implemented the complete frontend 1:1 voice calling experience integrated with the existing FastAPI LiveKit backend (`docs/LIVEKIT_BACKEND_REPORT.md`). Audio travels strictly through LiveKit WebRTC using short-lived backend-issued tokens—no LiveKit secrets are exposed to the browser, and application WebSockets carry signaling events only.

## Dependencies Added

- `livekit-client` — Official LiveKit browser WebRTC SDK (managed inside the persistent `CallProvider` so connections survive route changes).
- `lucide-react` — Crisp, accessible icons for call controls and history.

## Pages and Components Created

- [calls.ts (types)](file:///Users/firdosh/Desktop/kulfi/frontend/src/types/calls.ts) — TypeScript types matching the backend `/api/v1/calls` schemas.
- [calls.ts (API client)](file:///Users/firdosh/Desktop/kulfi/frontend/src/lib/api/calls.ts) — Centralized calls API wrapper (`createCall`, `getActiveCall`, `getCallDetail`, `getCallStatus`, `acceptCall`, `declineCall`, `cancelCall`, `endCall`, `getCallToken`, `getCallHistory`, `getCallAnalytics`).
- [CallProvider.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/calls/CallProvider.tsx) — Root-level persistent React context managing:
  - Authenticated `/api/v1/ws/calls` WebSocket signaling with automatic reconnection.
  - Authoritative `GET /api/v1/calls/active` state recovery on mount, after reconnect, and on errors.
  - LiveKit `Room` lifecycle, hidden remote `<audio>` track container (persists across all internal route navigations), microphone publishing, mute/unmute, permission-denied error messaging, partner reconnecting state, duration ticker from `accepted_at`, and full cleanup on end/logout.
- [CallOverlay.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/calls/components/CallOverlay.tsx) — Renders incoming call modal (`Accept`/`Decline`), outgoing call modal (`Calling…`/`Cancel`), expanded active call screen (`Mute`/`Minimize`/`End call`, live duration, real connection status, mic error alert), persistent floating mini-call widget, and dismissible call error toast.
- [CallButton.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/calls/components/CallButton.tsx) — Reusable **Call partner** / **Return to call** button on the dashboard and call history page.
- [GameCallBar.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/features/calls/components/GameCallBar.tsx) — Compact in-game active call indicator with Mute/Unmute and Expand actions that does not interrupt or reset during gameplay or WebSocket reconnects.
- [calls/page.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/app/calls/page.tsx) — Full **Call History** page (`/calls`) with summary metrics (`GET /api/v1/calls/analytics`), filters (`all`, `incoming`, `outgoing`, `missed`, `declined`), pagination, empty/loading/error states, and **Call partner** action.
- [calls.test.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/test/calls.test.tsx) — Unit/integration tests covering outgoing, incoming, accept/decline/cancel, active call expanded view, mute, mic permission error, floating mini-widget, `GameCallBar`, and call history filtering.

## Integrations

- [layout.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/app/layout.tsx): wrapped app in `<CallProvider>` with `<CallOverlay />` mounted once so active LiveKit audio never drops during Next.js App Router navigation.
- [AppNav.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/components/AppNav.tsx): added **Calls** (`/calls`) link and wired `cleanupOnLogout()` into the Log out button.
- [dashboard/page.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/app/dashboard/page.tsx): added `<CallButton />` and **Call history →** link inside the couple card (shown when both partners have joined).
- [games/session/[sessionId]/page.tsx](file:///Users/firdosh/Desktop/kulfi/frontend/src/app/games/session/[sessionId]/page.tsx): rendered `<GameCallBar />` during active gameplay.

## Test & Verification Results

- **Frontend unit tests (`npm test`)**: **5/5 files, 30/30 tests passed** (including 5 new voice call tests in `calls.test.tsx`).
- **Frontend lint (`npm run lint`)**: **0 errors** (2 pre-existing warnings in unrelated gameplay files).
- **Frontend type-check (`npx tsc --noEmit`)**: **Passed**.
- **Frontend production build (`npm run build`)**: **Passed** (14 routes compiled cleanly, including `/calls` at `6.36 kB`).

## Real Audio Testing & Remaining Limitations

- **Real two-browser audio connectivity was NOT verified** because `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` are not yet configured in `.env`. Component tests use mocked `useCall` state; real end-to-end audio verification requires pointing the backend at a LiveKit Cloud project or local LiveKit server.
- No frontend LiveKit environment variables are required—the frontend always reads `livekit_url` and the short-lived `token` from `POST /api/v1/calls/{call_id}/token`.
