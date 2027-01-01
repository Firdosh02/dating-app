import type { GameSession, SessionAnswer } from "@/types/api";

export type ClientSessionEvent =
  | { event: "join_session" }
  | { event: "leave_session" }
  | { event: "start_game" }
  | { event: "submit_answer"; question_id: string; answer: { kind?: "prediction" | "actual"; value: string } }
  | { event: "select_truth_dare"; choice: "truth" | "dare" }
  | { event: "truth_response"; response: string }
  | { event: "dare_complete" }
  | { event: "pass_prompt"; reason?: string }
  | { event: "next_question" }
  | { event: "request_session_state" }
  | { event: "heartbeat" };

export type ServerSessionEvent = {
  event: string;
  session_id: string;
  payload: Record<string, unknown>;
  timestamp: string;
};

const serverEvents = new Set([
  "session_joined", "partner_joined", "partner_disconnected", "game_started",
  "question_changed", "answer_submitted", "partner_answered", "progress_updated",
  "answers_revealed", "prompt_revealed", "truth_or_dare_selected", "waiting_for_partner",
  "score_updated", "partner_reconnected", "game_completed", "session_state", "error", "heartbeat",
]);

export function parseServerEvent(data: string): ServerSessionEvent | null {
  try {
    const parsed: unknown = JSON.parse(data);
    if (!parsed || typeof parsed !== "object") return null;
    const candidate = parsed as Partial<ServerSessionEvent>;
    if (
      typeof candidate.event !== "string" || !serverEvents.has(candidate.event) ||
      typeof candidate.session_id !== "string" || !candidate.payload ||
      typeof candidate.payload !== "object" || typeof candidate.timestamp !== "string"
    ) return null;
    return candidate as ServerSessionEvent;
  } catch {
    return null;
  }
}

export function sessionFromEvent(event: ServerSessionEvent): GameSession | null {
  const payload = event.payload;
  if (typeof payload.id !== "string" || typeof payload.status !== "string") return null;
  return payload as unknown as GameSession;
}

export function answersFromEvent(event: ServerSessionEvent): SessionAnswer[] | null {
  const answers = event.payload.answers;
  if (!Array.isArray(answers)) return null;
  if (!answers.every((answer) => answer && typeof answer === "object" && "user_id" in answer && "answer" in answer)) return null;
  return answers as SessionAnswer[];
}
