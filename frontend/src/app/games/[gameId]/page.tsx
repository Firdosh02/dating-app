"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Button, Card, ErrorText, Spinner } from "@/components/Ui";
import { getGameTypeMeta } from "@/features/gameplay/gameTypes";
import { createGameSession, getGame } from "@/lib/api/games";
import type { Game } from "@/types/api";

export default function GameDetailPage() {
  const params = useParams<{ gameId: string }>();
  const router = useRouter();
  const [game, setGame] = useState<Game | null>(null);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    let active = true;
    getGame(params.gameId)
      .then((value) => { if (active) setGame(value); })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Could not load this game.");
      });
    return () => { active = false; };
  }, [params.gameId]);

  async function startTogether() {
    setStarting(true);
    setError("");
    try {
      const session = await createGameSession(params.gameId);
      router.push(`/games/session/${session.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not open a game session.");
      setStarting(false);
    }
  }

  const meta = game ? getGameTypeMeta(game.game_type) : null;

  return <>
    <AppNav />
    <main className="mx-auto max-w-3xl px-5 py-8 sm:py-12">
      {!game && !error && <Spinner label="Opening your game…" />}
      {error && !game && <ErrorText>{error}</ErrorText>}
      {game && meta && <>
        <Link href="/games" className="text-sm font-semibold text-coral">← Back to Our Games</Link>
        <Card className="mt-5 overflow-hidden bg-[#f6e7df]">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-white/85 px-3 py-1 text-xs font-bold uppercase tracking-[.14em] text-[#9d5348]">
              Game preview
            </span>
            <span className="text-xs font-semibold uppercase tracking-[.12em] text-[#9d5348]">
              {meta.label}
            </span>
            <span className="ml-auto rounded-full bg-white/85 px-3 py-1 text-xs font-semibold text-muted">{game.generation_type === "daily" ? "Daily personalized" : "Made for you"}</span>
          </div>
          <h1 className="mt-4 font-display text-4xl font-semibold text-ink sm:text-5xl">{game.title}</h1>
          <p className="mt-4 max-w-2xl leading-7 text-muted">{game.description}</p>

          <dl className="mt-6 grid grid-cols-3 gap-3">
            <div className="rounded-2xl bg-white/75 p-3.5">
              <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">Game type</dt>
              <dd className="mt-1 text-sm font-semibold text-ink">{meta.label}</dd>
            </div>
            <div className="rounded-2xl bg-white/75 p-3.5">
              <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">Duration</dt>
              <dd className="mt-1 text-sm font-semibold text-ink">{game.estimated_duration} min</dd>
            </div>
            <div className="rounded-2xl bg-white/75 p-3.5">
              <dt className="text-[11px] font-bold uppercase tracking-wider text-muted">Questions</dt>
              <dd className="mt-1 text-sm font-semibold text-ink">{game.questions.length} rounds</dd>
            </div>
          </dl>

          <div className="mt-6 rounded-2xl bg-white/80 p-5">
            <p className="text-xs font-bold uppercase tracking-widest text-coral">How to play</p>
            <p className="mt-1.5 text-sm font-medium text-ink">{meta.tagline}</p>
            <ol className="mt-3 list-inside list-decimal space-y-1.5 text-sm leading-6 text-muted">
              {meta.steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
            {meta.mechanicNote && (
              <p className="mt-3 rounded-xl bg-[#fbf6f2] px-3 py-2 text-xs text-muted">
                {meta.mechanicNote}
              </p>
            )}
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-4">
            <Button disabled={starting} onClick={startTogether} className="bg-ink hover:bg-[#44363a]">
              {starting ? "Opening your shared room…" : "Play this together ↗"}
            </Button>
            <p className="text-xs text-muted">Opens your live two-player session{game.game_date ? ` · ${game.game_date}` : ""}</p>
          </div>
          {error && <div className="mt-4"><ErrorText>{error}</ErrorText></div>}
        </Card>

        <section aria-label="Game question preview" className="mt-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-2xl font-semibold text-ink">Preview of questions</h2>
              <p className="mt-1 text-sm text-muted">
                These cards are read-only previews. Click <strong>Play this together</strong> above to select and submit answers live.
              </p>
            </div>
          </div>

          <div className="space-y-3">
            {game.questions.map((question, index) => (
              <article
                key={question.id}
                className="rounded-[1.5rem] border border-dashed border-rose-200/90 bg-white/80 p-5 sm:p-6"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-bold uppercase tracking-widest text-muted">
                    Question {index + 1} of {game.questions.length} · Preview only
                  </p>
                  <span className="rounded-full bg-[#f6efe9] px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-muted">
                    {question.question_type.replaceAll("_", " ")}
                  </span>
                </div>
                <h3 className="mt-3 font-display text-lg font-semibold text-ink sm:text-xl">
                  {question.question_text}
                </h3>
                {question.options.length > 0 && (
                  <ul className="mt-3 flex flex-wrap gap-2" aria-label="Possible options (preview only)">
                    {question.options.map((option) => (
                      <li
                        key={option}
                        className="rounded-full border border-rose-100 bg-[#fbf6f2] px-3.5 py-1.5 text-xs font-medium text-muted"
                      >
                        {option}
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            ))}
          </div>
        </section>
      </>}
    </main>
  </>;
}
