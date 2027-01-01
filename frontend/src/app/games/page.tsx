"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AppNav } from "@/components/AppNav";
import { Button, Card, ErrorText, Spinner } from "@/components/Ui";
import { getActiveSessions, getGameTypes, generateGame } from "@/lib/api/games";
import type { ActiveSessionSummary, GameType, GameTypeInfo } from "@/types/api";

const presentation: Record<GameType, { icon: string; duration: string; detail: string; accent: string }> = {
  couple_trivia: { icon: "✦", duration: "Duration shown in preview", detail: "Answer the same personal questions and see where your stories overlap.", accent: "bg-[#f6e7df]" },
  would_you_rather: { icon: "↔", duration: "Duration shown in preview", detail: "Choose between two playful scenarios, then compare your picks.", accent: "bg-[#e9ebdf]" },
  this_or_that: { icon: "☼", duration: "Duration shown in preview", detail: "Quick preference rounds that spark easy conversation.", accent: "bg-[#f8ecdc]" },
  guess_your_partner: { icon: "♡", duration: "Duration shown in preview", detail: "Predict your partner’s answer, then let them reveal what they really think.", accent: "bg-[#f4e6eb]" },
  truth_or_dare: { icon: "✿", duration: "Duration shown in preview", detail: "Take turns choosing private truth or dare prompts. Passing is always okay.", accent: "bg-[#e4ebdf]" },
};

function findOpenSession(sessions: ActiveSessionSummary[], type: GameType): ActiveSessionSummary | undefined {
  // Always pick the single newest open session for this game_type so both partners
  // deterministically land in the exact same room even if older stale rooms exist.
  return sessions.find((s) => s.game_type === type);
}

export default function GamesPage() {
  const router = useRouter();
  const [types, setTypes] = useState<GameTypeInfo[]>([]);
  const [activeSessions, setActiveSessions] = useState<ActiveSessionSummary[]>([]);
  const [filter, setFilter] = useState<GameType | "all">("all");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<GameType | null>(null);
  const [error, setError] = useState("");
  const keys = useRef(new Map<GameType, string>());

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [available, sessions] = await Promise.all([
        getGameTypes(),
        getActiveSessions().catch(() => [] as ActiveSessionSummary[]),
      ]);
      setTypes(available);
      setActiveSessions(sessions);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load games.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function play(type: GameType) {
    if (busy) return;
    setBusy(type); setError("");
    try {
      // Check live waiting/active sessions first so Partner 2 automatically joins Partner 1's room
      const latest = await getActiveSessions().catch(() => activeSessions);
      setActiveSessions(latest);
      const open = findOpenSession(latest, type);
      if (open) {
        router.push(`/games/session/${open.session_id}`);
        return;
      }
      const key = keys.current.get(type) ?? crypto.randomUUID();
      keys.current.set(type, key);
      const game = await generateGame(type, key);
      keys.current.delete(type);
      router.push(`/games/${game.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not make that game. Retry to safely resume this request.");
    } finally {
      setBusy(null);
    }
  }

  const waitingForYou = activeSessions.filter((s) => s.partner_waiting);
  const visible = filter === "all" ? types : types.filter((item) => item.game_type === filter);

  return <><AppNav /><main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
    <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p className="text-sm text-coral">Find a new little moment</p>
        <h1 className="mt-2 font-display text-4xl font-semibold text-ink sm:text-5xl">Our games.</h1>
        <p className="mt-3 max-w-2xl leading-7 text-muted">Pick a way to connect. If your partner already started a room for a game type, clicking Play now will take you straight into their room.</p>
      </div>
      <Link href="/dashboard" className="text-sm font-semibold text-coral">← Back to today</Link>
    </div>

    {waitingForYou.length > 0 && (
      <section aria-label="Partner waiting" className="mt-6 rounded-[1.5rem] border border-coral/30 bg-[#fdeee9] p-5">
        <p className="text-xs font-bold uppercase tracking-widest text-coral">Your partner is waiting</p>
        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="font-display text-xl font-semibold text-ink">{waitingForYou[0].game_title}</p>
            <p className="text-sm text-muted">Room <span className="font-mono font-semibold text-ink">{waitingForYou[0].room_code}</span> · {waitingForYou[0].game_type.replaceAll("_", " ")}</p>
          </div>
          <Link href={`/games/session/${waitingForYou[0].session_id}`}>
            <Button className="bg-ink hover:bg-[#44363a]">Join partner’s room ↗</Button>
          </Link>
        </div>
      </section>
    )}

    <div className="mt-7 flex flex-wrap gap-2" role="group" aria-label="Filter games">
      <button onClick={() => setFilter("all")} aria-pressed={filter === "all"} className={`rounded-full px-4 py-2 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral ${filter === "all" ? "bg-ink text-white" : "border border-rose-200 bg-white text-ink"}`}>All games</button>
      {types.map((item) => <button key={item.game_type} onClick={() => setFilter(item.game_type)} aria-pressed={filter === item.game_type} className={`rounded-full px-4 py-2 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral ${filter === item.game_type ? "bg-ink text-white" : "border border-rose-200 bg-white text-ink"}`}>{item.name}</button>)}
    </div>
    {error && <div className="mt-5"><ErrorText>{error}</ErrorText></div>}
    {loading ? <div className="mt-9"><Spinner label="Finding games for two…" /></div> : <div className="mt-7 grid gap-4 md:grid-cols-2 xl:grid-cols-3">{visible.map((item) => {
      const visual = presentation[item.game_type];
      const open = findOpenSession(activeSessions, item.game_type);
      return <Card key={item.game_type} className="flex flex-col">
        <div className="flex items-start justify-between gap-2">
          <div className={`grid h-14 w-14 place-items-center rounded-2xl text-2xl text-ink ${visual.accent}`} aria-hidden>{visual.icon}</div>
          {open && (
            <span className={`rounded-full px-3 py-1 text-[11px] font-bold ${open.partner_waiting ? "bg-[#fdeee9] text-coral" : "bg-[#f6efe9] text-muted"}`}>
              {open.partner_waiting ? `Partner waiting · ${open.room_code}` : `Open room · ${open.room_code}`}
            </span>
          )}
        </div>
        <h2 className="mt-5 font-display text-2xl font-semibold text-ink">{item.name}</h2>
        <p className="mt-2 text-sm leading-6 text-muted">{visual.detail}</p>
        <div className="mt-4 rounded-2xl bg-[#fbf6f2] p-4"><p className="text-[11px] font-bold uppercase tracking-widest text-coral">How it works</p><p className="mt-1.5 text-sm leading-6 text-ink">{item.mechanics}</p></div>
        <div className="mt-auto flex items-center justify-between gap-3 pt-5">
          <span className="text-xs font-semibold text-muted">{open ? `Room ${open.room_code}` : visual.duration}</span>
          <Button disabled={busy !== null} onClick={() => void play(item.game_type)} className="bg-ink px-5 hover:bg-[#44363a]">
            {busy === item.game_type ? "Opening…" : open?.partner_waiting ? "Join room ↗" : open ? "Rejoin room ↗" : "Play now ↗"}
          </Button>
        </div>
      </Card>;
    })}</div>}
  </main></>;
}
