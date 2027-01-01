"use client";

import { useState } from "react";
import { Button, Card } from "@/components/Ui";
import { getGameTypeMeta } from "@/features/gameplay/gameTypes";
import type { Game, SessionParticipant } from "@/types/api";
import { PartnerStatus } from "./PartnerStatus";
import type { SocketStatus } from "@/lib/websocket/client";

export function WaitingRoom({
  sessionId,
  game,
  participants,
  currentUserId,
  partnerConnected,
  socketStatus,
  onReady,
  onClose,
}: {
  sessionId?: string;
  game: Game;
  participants: SessionParticipant[];
  currentUserId: string;
  partnerConnected: boolean | null;
  socketStatus: SocketStatus;
  onReady: () => void;
  onClose?: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const own = participants.find((participant) => participant.user_id === currentUserId);
  const partner = participants.find((participant) => participant.user_id !== currentUserId) ?? null;
  const meta = getGameTypeMeta(game.game_type ?? game.category);
  const roomCode = sessionId ? sessionId.slice(0, 8).toUpperCase() : null;

  async function copyRoomLink() {
    if (typeof window === "undefined") return;
    const url = sessionId ? `${window.location.origin}/games/session/${sessionId}` : window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <Card className="overflow-hidden bg-[#f6e7df]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-[.16em] text-[#9d5348]">
          {meta.label} · {game.estimated_duration} minutes · {game.questions.length} questions
        </p>
        {roomCode && (
          <span className="rounded-full bg-white/80 px-3 py-1 font-mono text-xs font-semibold text-ink">
            Room {roomCode}
          </span>
        )}
      </div>
      <h1 className="mt-4 font-display text-3xl font-semibold text-ink sm:text-4xl">{game.title}</h1>
      <p className="mt-3 leading-7 text-muted">
        Once you’re both here and mark yourselves ready, Question 1 begins simultaneously for both of you.
      </p>

      <div className="mt-6 rounded-2xl bg-white/70 p-4">
        <p className="text-xs font-bold uppercase tracking-widest text-coral">Quick rules</p>
        <p className="mt-1 text-sm text-ink">{meta.tagline}</p>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-2">
        {participants.map((participant) => (
          <div key={participant.user_id} className="flex items-center gap-3 rounded-2xl bg-white/80 px-4 py-3">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-[#f0d7cc] font-display font-semibold text-ink" aria-hidden>
              {participant.display_name.slice(0, 1).toUpperCase()}
            </span>
            <div>
              <p className="text-sm font-semibold text-ink">
                {participant.user_id === currentUserId ? `${participant.display_name} · you` : participant.display_name}
              </p>
              <p className="text-xs text-muted">{participant.ready ? "Ready to play" : "Getting settled"}</p>
            </div>
          </div>
        ))}
        {participants.length < 2 && (
          <div className="flex min-h-[4.25rem] items-center rounded-2xl border border-dashed border-rose-200 bg-white/40 px-4 text-sm text-muted">
            Waiting for your partner to join…
          </div>
        )}
      </div>

      {participants.length < 2 && (
        <div
          role="status"
          className="mt-4 rounded-2xl border border-amber-200 bg-amber-50/90 p-4 text-sm text-ink"
        >
          <p className="font-semibold">Your partner hasn’t joined this room yet.</p>
          <p className="mt-1 text-xs leading-5 text-muted">
            Both players must open the <strong>same session link</strong>{roomCode ? <> (Room <span className="font-mono font-semibold text-ink">{roomCode}</span>)</> : null} for the game to start. If you both clicked Play now separately, you may have opened two different games.
          </p>
          <button
            type="button"
            onClick={() => void copyRoomLink()}
            className="mt-3 inline-flex min-h-9 items-center rounded-full border border-amber-300 bg-white px-4 py-1.5 text-xs font-semibold text-ink transition hover:bg-amber-100/60"
          >
            {copied ? "Session link copied ✓" : "Copy session link for partner"}
          </button>
        </div>
      )}

      {partner && <div className="mt-4"><PartnerStatus partner={partner} connected={partnerConnected} socketStatus={socketStatus} /></div>}

      <div className="mt-7 flex flex-wrap items-center gap-4">
        <Button disabled={socketStatus !== "connected" || own?.ready} onClick={onReady} className="bg-ink hover:bg-[#44363a]">
          {own?.ready ? "You’re ready ✓" : "I’m ready to play"}
        </Button>
        {own?.ready && (
          <p role="status" className="text-sm text-muted">
            {participants.length < 2
              ? "Waiting for your partner to join this room and mark ready…"
              : "Waiting for your partner to mark ready…"}
          </p>
        )}
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="ml-auto rounded-full px-4 py-2 text-xs font-semibold text-muted underline decoration-rose-200 underline-offset-4 hover:text-ink"
          >
            Close room
          </button>
        )}
      </div>
    </Card>
  );
}
