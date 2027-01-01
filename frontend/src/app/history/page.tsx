"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Card, ErrorText, Spinner } from "@/components/Ui";
import { getCouple } from "@/lib/api/couples";
import { getHistory } from "@/lib/api/games";
import type { Game, GameType } from "@/types/api";

const types: { id: GameType | "all"; label: string }[] = [
  { id: "all", label: "All types" }, { id: "couple_trivia", label: "Couple Trivia" },
  { id: "would_you_rather", label: "Would You Rather" }, { id: "this_or_that", label: "This or That" },
  { id: "guess_your_partner", label: "Guess Your Partner" }, { id: "truth_or_dare", label: "Truth or Dare" },
];

export default function HistoryPage() {
  const [games, setGames] = useState<Game[]>([]);
  const [type, setType] = useState<GameType | "all">("all");
  const [mode, setMode] = useState<"all" | "daily" | "on_demand">("all");
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { const couple = await getCouple(); setGames(await getHistory(couple.id, 100, 0)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not load history."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const filtered = useMemo(() => games.filter((game) => (type === "all" || game.game_type === type) && (mode === "all" || game.generation_type === mode)), [games, mode, type]);
  const pageSize = 8;
  const pageCount = Math.ceil(filtered.length / pageSize);
  const shown = filtered.slice(page * pageSize, (page + 1) * pageSize);
  useEffect(() => { setPage(0); }, [type, mode]);

  return <><AppNav /><main className="mx-auto max-w-5xl px-5 py-10 sm:px-8"><p className="text-sm text-coral">Collected moments</p><h1 className="mt-2 font-display text-4xl font-semibold text-ink">Your game shelf.</h1><p className="mt-3 text-muted">Every question is another little thing you learned about each other.</p>
    <div className="mt-7 grid gap-3 sm:grid-cols-2"><label className="text-xs font-bold uppercase tracking-widest text-muted">Game type<select value={type} onChange={(event) => setType(event.target.value as GameType | "all")} className="mt-2 block w-full rounded-2xl border border-rose-200 bg-white px-4 py-3 text-sm font-medium normal-case tracking-normal text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral">{types.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label><label className="text-xs font-bold uppercase tracking-widest text-muted">Generation mode<select value={mode} onChange={(event) => setMode(event.target.value as typeof mode)} className="mt-2 block w-full rounded-2xl border border-rose-200 bg-white px-4 py-3 text-sm font-medium normal-case tracking-normal text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral"><option value="all">All modes</option><option value="daily">Daily</option><option value="on_demand">On demand</option></select></label></div>
    {loading ? <div className="mt-10"><Spinner label="Finding your games…" /></div> : error ? <div className="mt-8 space-y-4"><ErrorText>{error}</ErrorText><button onClick={() => void load()} className="text-sm font-semibold text-coral">Try again</button></div> : shown.length ? <><div className="mt-6 grid gap-4 sm:grid-cols-2">{shown.map((game) => <Card key={game.id} className="h-full"><div className="flex justify-between gap-3"><span className="text-xs font-bold uppercase tracking-widest text-coral">{game.game_type.replaceAll("_", " ")}</span><span className="text-xs text-muted">{game.generation_type.replaceAll("_", " ")}</span></div><h2 className="mt-4 font-display text-2xl font-semibold text-ink">{game.title}</h2><p className="mt-2 line-clamp-2 text-sm leading-6 text-muted">{game.description}</p><p className="mt-5 text-xs text-muted">{game.game_date ?? "On demand"} · {game.questions.length} questions · {game.estimated_duration} min · Ready to play</p><Link href={`/games/${game.id}`} className="mt-4 inline-flex font-semibold text-coral">View and replay ↗</Link></Card>)}</div><div className="mt-8 flex items-center justify-center gap-3"><button disabled={page <= 0} onClick={() => setPage((value) => Math.max(0, value - 1))} className="rounded-full border border-rose-200 px-5 py-3 text-sm font-semibold disabled:opacity-40">Newer</button><span className="text-sm text-muted">Page {page + 1} of {Math.max(1, pageCount)}</span><button disabled={page + 1 >= pageCount} onClick={() => setPage((value) => value + 1)} className="rounded-full border border-rose-200 px-5 py-3 text-sm font-semibold disabled:opacity-40">Older</button></div></> : <Card className="mt-8 text-center"><span className="text-4xl text-coral">✿</span><h2 className="mt-4 font-display text-2xl font-semibold">No games match these filters.</h2><p className="mt-2 text-sm text-muted">Try another type or mode, or make a new game.</p><Link href="/games" className="mt-5 inline-flex rounded-full bg-coral px-6 py-3 font-semibold text-white">Explore games →</Link></Card>}
  </main></>;
}
