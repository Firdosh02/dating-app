"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Button, Card, ErrorText, Spinner } from "@/components/Ui";
import { CallButton } from "@/features/calls/components/CallButton";
import { getCouple } from "@/lib/api/couples";
import { generateDailyGame, getActiveSessions, getDailyGame, getHistory, getGameTypes, generateGame } from "@/lib/api/games";
import type { ActiveSessionSummary, Couple, Game, GameTypeInfo, User } from "@/types/api";
import { getMe } from "@/lib/api/users";

function findOpenSession(sessions: ActiveSessionSummary[], type: GameTypeInfo["game_type"]): ActiveSessionSummary | undefined {
  // Always pick the single newest open session for this game_type so both partners
  // deterministically land in the exact same room even if older stale rooms exist.
  return sessions.find((s) => s.game_type === type);
}

export default function DashboardPage() {
  const [user, setUser] = useState<User | null>(null);
  const [couple, setCouple] = useState<Couple | null>(null);
  const [game, setGame] = useState<Game | null>(null);
  const [recent, setRecent] = useState<Game[]>([]);
  const [types, setTypes] = useState<GameTypeInfo[]>([]);
  const [activeSessions, setActiveSessions] = useState<ActiveSessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [busyType, setBusyType] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function refresh() {
    setLoading(true); setError("");
    try {
      const [me, pair, available, sessions] = await Promise.all([
        getMe(),
        getCouple(),
        getGameTypes(),
        getActiveSessions().catch(() => [] as ActiveSessionSummary[]),
      ]);
      setUser(me); setCouple(pair); setTypes(available); setActiveSessions(sessions);
      try { setGame(await getDailyGame(pair.id)); } catch { setGame(null); }
      setRecent(await getHistory(pair.id, 3));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not load your space."); }
    finally { setLoading(false); }
  }
  useEffect(() => { void refresh(); }, []);

  async function generateDaily() {
    if (!couple || busy) return;
    setBusy(true); setError("");
    try { setGame(await generateDailyGame(couple.id)); setRecent(await getHistory(couple.id, 3)); }
    catch (err) { setError(err instanceof Error ? err.message : "Daily game generation failed."); }
    finally { setBusy(false); }
  }

  async function openOrGenerateOnDemand(type: GameTypeInfo["game_type"]) {
    if (busyType) return;
    setBusyType(type); setError("");
    try {
      const latest = await getActiveSessions().catch(() => activeSessions);
      setActiveSessions(latest);
      const open = findOpenSession(latest, type);
      if (open) {
        window.location.assign(`/games/session/${open.session_id}`);
        return;
      }
      const created = await generateGame(type, crypto.randomUUID());
      window.location.assign(`/games/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Game generation failed.");
    } finally {
      setBusyType(null);
    }
  }

  const waitingForYou = activeSessions.filter((s) => s.partner_waiting);

  return <><AppNav /><main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
    <p className="text-sm text-coral">Your space together</p>
    <h1 className="mt-2 font-display text-4xl font-semibold tracking-tight text-ink sm:text-5xl">{user ? `Hi, ${user.display_name}.` : "A little closer, every day."}</h1>
    <p className="mt-3 text-muted">Here’s a small moment to make your own.</p>
    {loading ? <div className="mt-10"><Spinner label="Gathering your space…" /></div> : error && !couple ? <div className="mt-8 max-w-xl"><ErrorText>{error}</ErrorText><Link href="/onboarding" className="mt-4 inline-block font-semibold text-coral">Set up your couple space →</Link></div> : couple && <div className="mt-9 grid gap-6 lg:grid-cols-[1.55fr_.8fr]">
      <div className="space-y-7">
        {waitingForYou.length > 0 && (
          <section aria-label="Partner waiting" className="rounded-[1.6rem] border border-coral/30 bg-[#fdeee9] p-5 shadow-sm">
            <p className="text-xs font-bold uppercase tracking-[.15em] text-coral">Partner waiting for you</p>
            <div className="mt-2 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="font-display text-2xl font-semibold text-ink">{waitingForYou[0].game_title}</h2>
                <p className="text-sm text-muted">Room <span className="font-mono font-semibold text-ink">{waitingForYou[0].room_code}</span> · Ready when you are</p>
              </div>
              <Link href={`/games/session/${waitingForYou[0].session_id}`}>
                <Button className="bg-ink hover:bg-[#44363a]">Join room ↗</Button>
              </Link>
            </div>
          </section>
        )}

        <Card className="relative overflow-hidden bg-[#f6e7df]"><span className="absolute -right-4 -top-10 text-[10rem] text-white/45" aria-hidden>✦</span><div className="relative">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-[.16em] text-[#9d5348]"><span>✧</span> Today’s game {game && <span className="ml-auto rounded-full bg-white/70 px-3 py-1 normal-case tracking-normal">{game.estimated_duration} min</span>}</div>
          {game ? <><h2 className="mt-6 max-w-xl font-display text-3xl font-semibold text-ink sm:text-4xl">{game.title}</h2><p className="mt-3 max-w-xl leading-7 text-muted">{game.description}</p><div className="mt-7 flex flex-wrap items-center gap-3"><Link href={`/games/${game.id}`} className="inline-flex min-h-12 items-center rounded-full bg-ink px-6 font-semibold text-white hover:bg-[#44363a]">Play today’s game <span className="ml-3">↗</span></Link><span className="text-sm text-muted">{game.questions.length} little questions</span></div></> : <><h2 className="mt-6 font-display text-3xl font-semibold text-ink">A new game, made for you two.</h2><p className="mt-3 max-w-lg leading-7 text-muted">A fresh set of questions shaped by what you both love. Make today’s game whenever you’re ready.</p><Button disabled={busy} onClick={() => void generateDaily()} className="mt-7 bg-ink hover:bg-[#44363a]">{busy ? "Making your game…" : "Generate today’s game ✦"}</Button></>}
          {error && <div className="mt-5"><ErrorText>{error}</ErrorText></div>}
        </div></Card>

        <section aria-labelledby="explore-heading"><div className="mb-4 flex items-end justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-widest text-coral">Another way to connect</p><h2 id="explore-heading" className="mt-1 font-display text-2xl font-semibold text-ink">Explore more games</h2></div><Link href="/games" className="shrink-0 text-sm font-semibold text-coral">All games →</Link></div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{types.map((item) => {
            const open = findOpenSession(activeSessions, item.game_type);
            return <article key={item.game_type} className="flex items-center justify-between gap-3 rounded-3xl border border-rose-100 bg-white p-4 shadow-sm">
              <div className="min-w-0">
                <h3 className="truncate font-display text-lg font-semibold text-ink">{item.name}</h3>
                <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted">{open?.partner_waiting ? `Partner waiting in room ${open.room_code}` : item.mechanics}</p>
              </div>
              <Button disabled={busyType !== null} onClick={() => void openOrGenerateOnDemand(item.game_type)} className="min-h-10 shrink-0 px-4 py-2 text-xs">
                {busyType === item.game_type ? "Opening…" : open?.partner_waiting ? "Join room" : open ? "Rejoin" : "Play now"}
              </Button>
            </article>;
          })}</div>
        </section>

        <section><div className="mb-4 flex items-end justify-between"><h2 className="font-display text-2xl font-semibold text-ink">Recently made games</h2><Link href="/history" className="text-sm font-semibold text-coral">See history</Link></div>{recent.length ? <div className="grid gap-3 sm:grid-cols-3">{recent.map((item) => <article key={item.id} className="rounded-3xl border border-rose-100 bg-white p-5 shadow-sm"><p className="text-[11px] font-bold uppercase tracking-widest text-coral">{item.game_type.replaceAll("_", " ")} · {item.generation_type.replaceAll("_", " ")}</p><h3 className="mt-3 font-display text-lg font-semibold text-ink">{item.title}</h3><p className="mt-2 text-xs text-muted">{item.game_date ?? "On demand"} · {item.estimated_duration} min · Ready to play</p><Link href={`/games/${item.id}`} className="mt-4 inline-block text-sm font-semibold text-coral">Replay ↗</Link></article>)}</div> : <p className="rounded-3xl border border-dashed border-rose-200 p-6 text-sm text-muted">Your game shelf is waiting. Make a game to start collecting little moments here.</p>}</section>
      </div>
      <aside className="space-y-5"><Card><p className="text-xs font-bold uppercase tracking-[.15em] text-coral">Your two-person world</p><h2 className="mt-3 font-display text-2xl font-semibold text-ink">{couple.name}</h2><div className="mt-5 space-y-3">{couple.members.map((member, index) => <div key={member.id} className="flex items-center gap-3"><span className={`grid h-11 w-11 place-items-center rounded-full ${index ? "bg-[#dce0cd]" : "bg-[#f0d7cc]"} font-display text-lg font-semibold text-ink`}>{member.display_name.slice(0, 1).toUpperCase()}</span><div><p className="font-semibold text-ink">{member.display_name}</p><p className="text-xs text-muted">Here, in your space</p></div></div>)}</div><div className="mt-5 flex flex-wrap items-center gap-3">{couple.members.length >= 2 && <CallButton />}<Link href="/calls" className="text-sm font-semibold text-coral">Call history →</Link></div><Link href="/onboarding" className="mt-4 inline-block text-sm font-semibold text-coral">Invite your person →</Link></Card><Card className="bg-[#e9ebdf]"><p className="text-xs font-bold uppercase tracking-[.15em] text-[#707957]">A small reminder</p><p className="mt-3 font-display text-xl leading-7 text-ink">Being known is its own kind of magic.</p><span className="mt-4 inline-block text-[#707957]">✿</span></Card></aside>
    </div>}
  </main></>;
}
