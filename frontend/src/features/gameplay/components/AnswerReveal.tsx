import type { SessionAnswer, SessionParticipant } from "@/types/api";

export function AnswerReveal({
  answers,
  participants,
  heading = "You both answered",
}: {
  answers: SessionAnswer[];
  participants: SessionParticipant[];
  heading?: string;
}) {
  return (
    <section
      aria-live="polite"
      className="animate-[fade-in_.35s_ease-out] rounded-3xl border border-rose-100 bg-[#fffaf7] p-5 sm:p-6"
    >
      <p className="text-xs font-bold uppercase tracking-[.15em] text-coral">{heading}</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {answers.map((answer) => {
          const participant = participants.find((item) => item.user_id === answer.user_id);
          return (
            <div
              key={`${answer.user_id}-${answer.question_id ?? "current"}`}
              className="rounded-2xl border border-rose-100/70 bg-white p-4 shadow-sm"
            >
              <p className="text-xs font-semibold text-muted">
                {participant?.display_name ?? "Partner"}
              </p>
              <p className="mt-2 font-display text-lg font-semibold text-ink">
                {answer.answer.value}
              </p>
            </div>
          );
        })}
      </div>
      <p className="mt-4 text-sm leading-6 text-muted">
        Take a moment to share what made each answer feel right.
      </p>
    </section>
  );
}
