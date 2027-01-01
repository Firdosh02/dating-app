"use client";

import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/Ui";
import { AnswerOptions } from "./AnswerOptions";
import { AnswerReveal } from "./AnswerReveal";
import type { Game, GameSession, User } from "@/types/api";

type Props = {
  game: Game;
  session: GameSession;
  user: User;
  submitting: boolean;
  socketConnected: boolean;
  onAnswer: (questionId: string, value: string, kind?: "prediction" | "actual") => void;
  onTruthDare: (action: "truth" | "dare" | "respond" | "complete" | "pass", value?: string) => Promise<void>;
  onNext: () => void;
};

export function MechanicRound({ game, session, user, submitting, socketConnected, onAnswer, onTruthDare, onNext }: Props) {
  const question = session.current_question;
  const [selected, setSelected] = useState("");
  const [response, setResponse] = useState("");
  const [busy, setBusy] = useState(false);
  const [guessScore, setGuessScore] = useState<{ correct: number; total: number }>({ correct: 0, total: 0 });
  useEffect(() => { setSelected(""); setResponse(""); }, [session.current_position]);
  const answers = session.revealed_answers ?? [];
  const prediction = answers.find((item) => item.answer.kind === "prediction");
  const actual = answers.find((item) => item.answer.kind === "actual");
  const matched = Boolean(prediction && actual && prediction.answer.value === actual.answer.value);
  const ownGuess = useMemo(() => {
    if (!question || game.game_type !== "guess_your_partner" || !session.revealed_answers) return null;
    const key = `togetherai-guess-score:${session.id}:${user.id}`;
    let saved = { questions: [] as string[], correct: 0 };
    try { const parsed = JSON.parse(sessionStorage.getItem(key) ?? "null") as { questions?: string[]; correct?: number } | null; if (parsed) saved = { questions: parsed.questions ?? [], correct: parsed.correct ?? 0 }; } catch { /* Ignore malformed local progress; the backend remains authoritative for final results. */ }
    if (!saved.questions.includes(question.id) && prediction && actual) {
      saved.questions.push(question.id);
      if (prediction.answer.value?.toLocaleLowerCase() === actual.answer.value?.toLocaleLowerCase() && prediction.user_id === user.id) saved.correct += 1;
      sessionStorage.setItem(key, JSON.stringify(saved));
    }
    return { correct: saved.correct, total: saved.questions.length };
  }, [actual, game.game_type, prediction, question, session.id, session.revealed_answers, user.id]);
  useEffect(() => { if (ownGuess) setGuessScore(ownGuess); }, [ownGuess]);
  if (!question) return <p role="alert" className="rounded-2xl bg-red-50 p-4 text-sm text-red-800">The current question is unavailable.</p>;

  const submittingAnswer = (kind?: "prediction" | "actual") => onAnswer(question.id, selected, kind);
  const binary = game.game_type === "would_you_rather" || game.game_type === "this_or_that";
  const label = game.game_type === "guess_your_partner"
    ? session.expected_action === "prediction" ? "Your prediction" : "Your actual answer"
    : game.game_type === "truth_or_dare" ? "Your turn" : game.game_type === "would_you_rather" ? "Choose your scenario" : game.game_type === "this_or_that" ? "Your preference" : "Choose your answer";

  return <section aria-label={`${game.game_type.replaceAll("_", " ")} round`} className="rounded-[1.6rem] border border-rose-100/80 bg-white p-6 shadow-card sm:p-8">
    <p className="text-xs font-bold uppercase tracking-widest text-coral">Question {question.position} of {session.question_count}</p>
    <h2 className="mt-3 font-display text-2xl font-semibold leading-snug text-ink sm:text-3xl">{question.question_text}</h2>

    {game.game_type === "truth_or_dare" ? <div className="mt-6">
      {session.expected_action === "waiting_turn" ? <div role="status" className="rounded-2xl bg-[#fbf6f2] p-5"><p className="font-semibold text-ink">Your partner’s turn</p><p className="mt-1 text-sm text-muted">Their choice and prompt stay private until they finish this turn.</p>{session.partner_answer_submitted && <Button disabled={!socketConnected} onClick={onNext} className="mt-4 bg-ink hover:bg-[#44363a]">{question.position >= session.question_count ? "Finish game" : "Next turn →"}</Button>}</div>
      : question.content?.prompt ? <div className="rounded-2xl bg-[#fbf6f2] p-5"><p className="text-xs font-bold uppercase tracking-widest text-coral">Private {String(question.content.selected)} prompt</p><p className="mt-2 font-display text-xl font-semibold text-ink">{String(question.content.prompt)}</p>{question.content.selected === "truth" ? <><label className="mt-5 block text-sm font-semibold text-ink" htmlFor="truth-response">Your response</label><textarea id="truth-response" value={response} onChange={(event) => setResponse(event.target.value)} maxLength={2000} rows={4} className="mt-2 w-full rounded-2xl border border-rose-200 bg-white p-4 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral" /></> : <p className="mt-4 text-sm text-muted">When you’re ready, mark this dare complete.</p>}<div className="mt-4 flex flex-wrap gap-3"><Button disabled={!socketConnected || submitting || (question.content.selected === "truth" && !response.trim())} onClick={() => void onTruthDare(question.content?.selected === "truth" ? "respond" : "complete", response)} className="bg-ink hover:bg-[#44363a]">{submitting ? "Saving…" : question.content.selected === "truth" ? "Submit truth" : "I completed the dare"}</Button></div></div>
      : session.own_answer_submitted ? <div role="status" className="rounded-2xl bg-[#fbf6f2] p-5"><p className="font-semibold text-ink">Your turn is saved.</p><p className="mt-1 text-sm text-muted">Your partner’s turn is next. They will not see your private prompt.</p><Button disabled={!socketConnected} onClick={onNext} className="mt-4 bg-ink hover:bg-[#44363a]">{question.position >= session.question_count ? "Finish game" : "Next turn →"}</Button></div>
      : <><p className="mt-2 text-sm text-muted">Choose truth or dare. You may pass this turn.</p><div className="mt-4 grid gap-3 sm:grid-cols-2"><button disabled={!socketConnected || submitting} onClick={() => void onTruthDare("truth")} className="min-h-20 rounded-2xl border-2 border-rose-100 bg-[#fbf6f2] p-5 text-left font-display text-xl font-semibold text-ink hover:border-coral focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral disabled:opacity-50">Truth</button><button disabled={!socketConnected || submitting} onClick={() => void onTruthDare("dare")} className="min-h-20 rounded-2xl border-2 border-rose-100 bg-[#fbf6f2] p-5 text-left font-display text-xl font-semibold text-ink hover:border-coral focus-visible:outline focus-visible:outline-2 focus-visible:outline-coral disabled:opacity-50">Dare</button></div><button type="button" disabled={!socketConnected || submitting} onClick={() => void onTruthDare("pass")} className="mt-4 rounded-full px-4 py-2 text-sm font-semibold text-coral underline decoration-rose-200 underline-offset-4 disabled:opacity-50">Pass this turn</button></>}
    </div> : <>
      <p className="mt-3 text-sm font-semibold text-muted">{game.game_type === "guess_your_partner" ? session.expected_action === "prediction" ? "Predict which answer your partner will choose." : "Choose the answer that feels true for you." : binary ? "Choose one option." : "Select one answer below."}</p>
      {!session.own_answer_submitted && <AnswerOptions question={question} category={game.game_type} value={selected} disabled={!socketConnected || submitting} onChange={setSelected} variant={game.game_type === "would_you_rather" ? "scenario" : game.game_type === "this_or_that" ? "preference" : "default"} />}
      {!session.own_answer_submitted && <Button disabled={!socketConnected || submitting || !selected} onClick={() => submittingAnswer(game.game_type === "guess_your_partner" ? session.expected_action === "prediction" ? "prediction" : "actual" : undefined)} className="mt-5 bg-ink hover:bg-[#44363a]">{submitting ? "Saving…" : game.game_type === "guess_your_partner" && session.expected_action === "prediction" ? "Submit prediction" : game.game_type === "guess_your_partner" ? "Submit your answer" : binary ? "Lock in choice" : "Submit answer"}</Button>}
      {session.own_answer_submitted && !session.revealed_answers && <div role="status" className="mt-5 rounded-2xl bg-[#fbf6f2] p-4 text-sm text-muted">Waiting for your partner. Your answer is saved privately.</div>}
      {session.revealed_answers && <div className="mt-5 space-y-4"><AnswerReveal answers={session.revealed_answers} participants={session.participants} heading={game.game_type === "guess_your_partner" ? "Prediction compared with the real answer" : game.game_type === "this_or_that" ? "Preference reveal" : game.game_type === "would_you_rather" ? "Scenario reveal" : "You both answered"} />
        {binary && <p role="status" className="rounded-2xl bg-[#f6e7df] p-4 text-sm font-semibold text-ink">{matched ? game.game_type === "this_or_that" ? "You matched on this one ✦" : "You chose the same scenario ✦" : "Different picks make good conversation."}</p>}
        {game.game_type === "guess_your_partner" && <div className="rounded-2xl bg-[#f6e7df] p-4"><p className="font-semibold text-ink">{matched ? "Your prediction was right ✦" : "Your prediction was different this time."}</p><p className="mt-1 text-sm text-muted">Your session score: {guessScore.correct} correct of {guessScore.total} revealed · {guessScore.total ? Math.round(100 * guessScore.correct / guessScore.total) : 0}% accuracy</p></div>}
        <Button disabled={!socketConnected || busy} onClick={() => { setBusy(true); onNext(); window.setTimeout(() => setBusy(false), 800); }} className="bg-ink hover:bg-[#44363a]">{question.position >= session.question_count ? "Finish game" : "Next question →"}</Button>
      </div>}
    </>}
  </section>;
}
