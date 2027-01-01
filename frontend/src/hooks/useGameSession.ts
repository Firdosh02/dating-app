"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getGameSession } from "@/lib/api/games";
import { completeDare, passPrompt, respondTruth, selectTruthDare, submitSessionAnswer } from "@/lib/api/games";
import { answersFromEvent, sessionFromEvent, type ServerSessionEvent } from "@/lib/websocket/events";
import { SessionSocketClient, type SocketStatus } from "@/lib/websocket/client";
import type { GameSession } from "@/types/api";

export function useGameSession(sessionId: string) {
  const [session, setSession] = useState<GameSession | null>(null);
  const [status, setStatus] = useState<SocketStatus>("connecting");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [partnerConnected, setPartnerConnected] = useState<boolean | null>(null);
  const clientRef = useRef<SessionSocketClient | null>(null);
  const refreshRef = useRef<() => Promise<void>>(async () => undefined);
  const hasConnectedRef = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const current = await getGameSession(sessionId);
      setSession(current);
      setSubmitting(current.own_answer_submitted);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not restore this game session.");
    }
  }, [sessionId]);

  useEffect(() => {
    refreshRef.current = refresh;
  }, [refresh]);

  const handleEvent = useCallback((event: ServerSessionEvent) => {
    if (event.event === "session_state" || event.event === "game_started" || event.event === "question_changed" || event.event === "game_completed") {
      const next = sessionFromEvent(event);
      if (next) setSession(next);
      setSubmitting(false);
      setError("");
    }
    if (event.event === "answer_submitted") {
      setSubmitting(false);
      setSession((current) => current ? { ...current, own_answer_submitted: true } : current);
    }
    if (event.event === "partner_answered") {
      setSession((current) => current ? { ...current, partner_answer_submitted: true } : current);
      void refreshRef.current();
    }
    if (event.event === "progress_updated") void refreshRef.current();
    if (event.event === "answers_revealed") {
      const revealed = answersFromEvent(event);
      if (revealed) setSession((current) => current ? { ...current, revealed_answers: revealed } : current);
    }
    if (event.event === "prompt_revealed" || event.event === "truth_or_dare_selected" || event.event === "waiting_for_partner" || event.event === "partner_reconnected" || event.event === "score_updated") void refreshRef.current();
    if (event.event === "error") {
      const detail = event.payload.detail;
      setError(typeof detail === "string" ? detail : "That gameplay action could not be completed.");
      setSubmitting(false);
      void refreshRef.current();
    }
    if (event.event === "partner_joined") {
      setPartnerConnected(true);
      void refreshRef.current();
    }
    if (event.event === "partner_disconnected") {
      setPartnerConnected(false);
      void refreshRef.current();
    }
    if (event.event === "session_joined") void refreshRef.current();
  }, []);

  useEffect(() => {
    let mounted = true;
    const socket = new SessionSocketClient(sessionId, {
      onStatus: (nextStatus) => {
        if (!mounted) return;
        if (nextStatus === "connected" && hasConnectedRef.current) void refreshRef.current();
        if (nextStatus === "connected") hasConnectedRef.current = true;
        setStatus(nextStatus);
      },
      onEvent: (event) => { if (mounted) handleEvent(event); },
      onError: (message) => { if (mounted) setError(message); },
    });
    clientRef.current = socket;
    void refresh();
    socket.connect();
    return () => {
      mounted = false;
      socket.close();
      clientRef.current = null;
    };
  }, [handleEvent, refresh, sessionId]);

  const startGame = useCallback(() => {
    setError("");
    if (!clientRef.current?.send({ event: "start_game" })) {
      setError("Reconnect before marking yourself ready.");
    }
  }, []);

  const submitAnswer = useCallback((questionId: string, value: string, kind?: "prediction" | "actual") => {
    const normalized = value.trim();
    if (!normalized || submitting || session?.own_answer_submitted) return;
    setError("");
    setSubmitting(true);
    void submitSessionAnswer(session!.id, questionId, normalized, kind)
      .then((next) => { setSession(next); setSubmitting(false); })
      .catch((cause: unknown) => { setSubmitting(false); setError(cause instanceof Error ? cause.message : "Your answer could not be saved."); void refreshRef.current(); });
  }, [session?.id, session?.own_answer_submitted, submitting]);

  const submitTruthDare = useCallback(async (action: "truth" | "dare" | "respond" | "complete" | "pass", value = "") => {
    if (!session || submitting) return;
    setSubmitting(true); setError("");
    try {
      const next = action === "truth" || action === "dare" ? await selectTruthDare(session.id, action)
        : action === "respond" ? await respondTruth(session.id, value)
        : action === "complete" ? await completeDare(session.id)
        : await passPrompt(session.id, value || undefined);
      setSession(next);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "That prompt action could not be saved.");
      await refreshRef.current();
    } finally { setSubmitting(false); }
  }, [session, submitting]);

  const nextQuestion = useCallback(() => {
    setError("");
    if (!clientRef.current?.send({ event: "next_question" })) {
      setError("Reconnect before continuing.");
    }
  }, []);

  const reconnect = useCallback(() => {
    setError("");
    clientRef.current?.reconnect();
  }, []);

  return {
    session,
    status,
    error,
    submitting,
    partnerConnected,
    startGame,
    submitAnswer,
    submitTruthDare,
    nextQuestion,
    reconnect,
    refresh,
  };
}
