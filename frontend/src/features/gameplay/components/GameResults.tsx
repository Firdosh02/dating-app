import Link from "next/link";
import { Button, Card } from "@/components/Ui";
import type { Game, SessionParticipant, SessionResult } from "@/types/api";

export function GameResults({ result, game }: { result: SessionResult; game: Game }) {
  const seconds = result.started_at && result.completed_at
    ? Math.max(0, Math.round((Date.parse(result.completed_at) - Date.parse(result.started_at)) / 1000))
    : null;
  const duration = seconds === null ? "—" : seconds < 60 ? `${seconds} sec` : `${Math.round(seconds / 60)} min`;
  const participantName = (id: string) => result.participants.find((person: SessionParticipant) => person.user_id === id)?.display_name ?? "Partner";
  const metrics = result.results ?? {};
  const numeric = (key: string) => typeof metrics[key] === "number" ? metrics[key] as number : null;
  const summary = game.game_type === "guess_your_partner"
    ? [["Correct predictions", numeric("correct_predictions")], ["Prediction accuracy", numeric("prediction_accuracy_percent") === null ? null : `${numeric("prediction_accuracy_percent")}%`], ["Total score", numeric("total_score")]]
    : game.game_type === "truth_or_dare"
      ? [["Completed prompts", numeric("completed_prompts")], ["Passed prompts", numeric("passed_prompts")], ["Participating turns", numeric("participating_turns")]]
      : game.game_type === "this_or_that"
        ? [["Match percentage", numeric("match_percentage") === null ? null : `${numeric("match_percentage")}%`], ["Matching picks", numeric("matching_answers")], ["Rounds compared", numeric("questions_compared")]]
        : [["Matching answers", numeric("matching_answers")], ["Rounds compared", numeric("questions_compared")], ["Match percentage", numeric("match_percentage") === null ? null : `${numeric("match_percentage")}%`]];
  return <div className="space-y-5">
    <Card className="overflow-hidden bg-[#f6e7df] text-center">
      <span className="text-3xl text-coral" aria-hidden>✦</span>
      <p className="mt-3 text-xs font-bold uppercase tracking-[.16em] text-[#9d5348]">A moment shared</p>
      <h1 className="mt-3 font-display text-4xl font-semibold text-ink">You made it through together.</h1>
      <p className="mx-auto mt-3 max-w-lg leading-7 text-muted">{game.title} is complete. Thanks for making time to learn a little more about each other.</p>
      <div className="mx-auto mt-6 grid max-w-2xl grid-cols-2 gap-3 text-left sm:grid-cols-3">
        {summary.map(([label, value]) => value !== null && <div key={String(label)} className="rounded-2xl bg-white/80 p-4"><p className="text-xs text-muted">{label}</p><p className="mt-1 font-display text-2xl font-semibold text-ink">{value}</p></div>)}
        <div className="rounded-2xl bg-white/80 p-4"><p className="text-xs text-muted">Time together</p><p className="mt-1 font-display text-2xl font-semibold text-ink">{duration}</p></div>
      </div>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link href="/dashboard"><Button className="bg-ink hover:bg-[#44363a]">Back to your space</Button></Link>
        <Link href={`/games/${game.id}`} className="inline-flex min-h-12 items-center rounded-full border border-rose-200 bg-white px-6 text-sm font-semibold text-ink hover:bg-[#fff6f1]">Play this game again</Link>
        <Link href="/games" className="inline-flex min-h-12 items-center rounded-full border border-rose-200 bg-white px-6 text-sm font-semibold text-ink hover:bg-[#fff6f1]">Explore more games</Link>
      </div>
    </Card>
    <Card>
      <h2 className="font-display text-2xl font-semibold text-ink">{game.game_type === "truth_or_dare" ? "Your shared turns" : game.game_type === "guess_your_partner" ? "Predictions and answers" : "Your answers, together"}</h2>
      <div className="mt-5 space-y-4">
        {game.questions.map((question) => <article key={question.id} className="rounded-2xl bg-[#fbf6f2] p-4">
          <p className="font-display text-lg font-semibold text-ink">{question.question_text}</p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {result.answers.filter((answer) => answer.question_id === question.id).map((answer) => <div key={answer.user_id} className="rounded-xl bg-white p-3">
              <p className="text-xs font-semibold text-muted">{participantName(answer.user_id)}</p>
              <p className="mt-1 text-sm text-ink">{answer.answer.value}</p>
            </div>)}
          </div>
        </article>)}
      </div>
    </Card>
  </div>;
}
