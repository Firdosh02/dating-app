"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Button, Card, ErrorText, Spinner } from "@/components/Ui";
import { GameCallBar } from "@/features/calls/components/GameCallBar";
import { GameProgress } from "@/features/gameplay/components/GameProgress";
import { MechanicRound } from "@/features/gameplay/components/MechanicRound";
import { PartnerStatus } from "@/features/gameplay/components/PartnerStatus";
import { WaitingRoom } from "@/features/gameplay/components/WaitingRoom";
import { getGameTypeMeta } from "@/features/gameplay/gameTypes";
import { useGameSession } from "@/hooks/useGameSession";
import { abandonGameSession, getGame } from "@/lib/api/games";
import { getMe } from "@/lib/api/users";
import type { Game, User } from "@/types/api";

export default function LiveGamePage() {
  const params = useParams<{ sessionId: string }>();
  const router = useRouter();
  const { session, status, error, submitting, partnerConnected, startGame, submitAnswer, submitTruthDare, nextQuestion, reconnect, refresh } = useGameSession(params.sessionId);
  const [game, setGame] = useState<Game | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loadingError, setLoadingError] = useState("");
  useEffect(() => { let active = true; getMe().then((value) => { if (active) setUser(value); }).catch(() => { if (active) setLoadingError("Could not load your profile. Please sign in again."); }); return () => { active = false; }; }, []);
  useEffect(() => { if (!session?.game_id) return; let active = true; getGame(session.game_id).then((value) => { if (active) setGame(value); }).catch((cause: unknown) => { if (active) setLoadingError(cause instanceof Error ? cause.message : "Could not load this game."); }); return () => { active = false; }; }, [session?.game_id]);
  useEffect(() => { if (session?.status === "completed") router.replace(`/games/session/${params.sessionId}/results`); }, [params.sessionId, router, session?.status]);
  const partner = session?.participants.find((person) => person.user_id !== user?.id) ?? null;
  const meta = game ? getGameTypeMeta(game.game_type) : null;

  return <><AppNav /><main className="mx-auto max-w-3xl px-5 py-8 sm:py-12"><Link href="/dashboard" className="text-sm font-semibold text-coral">← Back to your space</Link>
    {(!session || !user) && !loadingError && <div className="mt-8"><Spinner label="Restoring your shared game…" /></div>}
    {loadingError && <div className="mt-6 space-y-3"><ErrorText>{loadingError}</ErrorText><Button onClick={() => void refresh()} className="bg-ink hover:bg-[#44363a]">Retry</Button></div>}
    {session && user && game && session.status === "waiting" && <div className="mt-5"><WaitingRoom sessionId={session.id} game={game} participants={session.participants} currentUserId={user.id} partnerConnected={partnerConnected} socketStatus={status} onReady={startGame} onClose={() => { void abandonGameSession(session.id).then(() => router.push("/games")).catch(() => void refresh()); }} /></div>}
    {session && user && game && meta && session.status === "active" && <div className="mt-5 space-y-5"><GameCallBar /><Card className="bg-[#f6e7df]"><div className="flex flex-wrap items-start justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-[.16em] text-[#9d5348]">{meta.label} · playing together</p><h1 className="mt-2 font-display text-3xl font-semibold text-ink">{game.title}</h1></div><span className="rounded-full bg-white/80 px-3 py-1.5 text-xs font-semibold text-muted">{game.estimated_duration} min</span></div><div className="mt-6"><GameProgress current={session.current_position} total={session.question_count} /></div><div className="mt-5"><PartnerStatus partner={partner} connected={partnerConnected} socketStatus={status} /></div></Card>
      <MechanicRound game={game} session={session} user={user} submitting={submitting} socketConnected={status === "connected"} onAnswer={submitAnswer} onTruthDare={submitTruthDare} onNext={nextQuestion} />
    </div>}
    {session?.status === "abandoned" && <div className="mt-6"><Card><h1 className="font-display text-2xl font-semibold text-ink">This game session has ended.</h1><p className="mt-2 text-sm text-muted">Head back to your space to choose another moment together.</p><Link href="/games" className="mt-5 inline-flex font-semibold text-coral">Explore games →</Link></Card></div>}
    {error && <div className="mt-5 space-y-3"><ErrorText>{error}</ErrorText><Button onClick={() => void refresh()} className="bg-ink hover:bg-[#44363a]">Retry sync</Button></div>}
    {(status === "failed" || status === "reconnecting") && <Card className="mt-5 border-amber-200 bg-amber-50/70"><p className="text-sm font-semibold text-ink">{status === "reconnecting" ? "Reconnecting to your shared game…" : "Your live connection is paused."}</p><p className="mt-1 text-sm text-muted">Your saved session and answers are safe. Reconnect to restore the latest backend state.</p><Button onClick={reconnect} className="mt-4 bg-ink hover:bg-[#44363a]">Reconnect</Button></Card>}
  </main></>;
}
