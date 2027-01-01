"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Card, ErrorText, Spinner } from "@/components/Ui";
import { GameResults } from "@/features/gameplay/components/GameResults";
import { getGame, getSessionResults } from "@/lib/api/games";
import type { Game, SessionResult } from "@/types/api";

export default function GameResultsPage() {
  const params = useParams<{ sessionId: string }>();
  const [result, setResult] = useState<SessionResult | null>(null);
  const [game, setGame] = useState<Game | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getSessionResults(params.sessionId).then(async (value) => {
      const sourceGame = await getGame(value.game_id);
      if (active) {
        setResult(value);
        setGame(sourceGame);
      }
    }).catch((cause: unknown) => {
      if (active) setError(cause instanceof Error ? cause.message : "Could not load your game results.");
    });
    return () => { active = false; };
  }, [params.sessionId]);

  return <>
    <AppNav />
    <main className="mx-auto max-w-3xl px-5 py-8 sm:py-12">
      <Link href="/dashboard" className="text-sm font-semibold text-coral">← Back to your space</Link>
      {!result && !error && <div className="mt-8"><Spinner label="Gathering your shared answers…" /></div>}
      {error && <div className="mt-6 space-y-4"><ErrorText>{error}</ErrorText><Link href={`/games/session/${params.sessionId}`} className="text-sm font-semibold text-coral">Return to your game →</Link></div>}
      {result && game && <div className="mt-5"><GameResults result={result} game={game} /></div>}
      {result && !game && !error && <Card className="mt-5"><Spinner label="Opening your game summary…" /></Card>}
    </main>
  </>;
}
