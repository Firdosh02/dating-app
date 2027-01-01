import type { GameQuestion } from "@/types/api";

export function AnswerOptions({
  question,
  category,
  value,
  disabled,
  onChange,
  variant,
}: {
  question: GameQuestion;
  category?: string;
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
  variant?: "default" | "scenario" | "preference";
}) {
  if (question.options.length > 0) {
    const isBinary =
      question.options.length === 2 &&
      (category === "would_you_rather" || category === "this_or_that" || question.question_type === "this_or_that");
    return (
      <div
        role="radiogroup"
        aria-label="Choose your answer"
        className={`mt-6 grid gap-3 ${isBinary ? "sm:grid-cols-2" : "sm:grid-cols-2"}`}
      >
        {question.options.map((option, index) => {
          const selected = value === option;
          return (
            <button
              key={option}
              type="button"
              role="radio"
              aria-checked={selected}
              disabled={disabled}
              onClick={() => onChange(option)}
              className={`group flex min-h-16 items-center gap-3.5 rounded-2xl border-2 px-5 py-4 text-left text-sm font-medium transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-coral disabled:cursor-not-allowed disabled:opacity-60 ${
                selected
                  ? "border-coral bg-[#f9e5dd] text-[#7c342b] shadow-sm ring-2 ring-coral/15"
                  : "border-[#efe2da] bg-[#fbf6f2] text-ink hover:border-coral/50 hover:bg-[#f7ece5]"
              }`}
            >
              <span
                aria-hidden
                className={`grid h-5 w-5 shrink-0 place-items-center rounded-full border-2 transition ${
                  selected
                    ? "border-coral bg-coral"
                    : "border-[#cbbab1] bg-white group-hover:border-coral/70"
                }`}
              >
                {selected && <span className="h-2 w-2 rounded-full bg-white" />}
              </span>
              <span className={`flex-1 leading-snug ${variant === "scenario" ? "text-base font-semibold sm:text-lg" : variant === "preference" ? "text-lg font-semibold" : ""}`}>
                {isBinary && (
                  <span className="mb-0.5 block text-[10px] font-bold uppercase tracking-[.14em] text-muted">
                    Option {index === 0 ? "A" : "B"}
                  </span>
                )}
                {option}
              </span>
              {selected && (
                <span className="text-xs font-bold text-coral" aria-hidden>
                  Selected
                </span>
              )}
            </button>
          );
        })}
      </div>
    );
  }

  const isDare = question.question_type === "dare";
  const isTruth = question.question_type === "truth";
  const placeholder = isDare
    ? "Describe how you completed the dare…"
    : isTruth
      ? "Share your honest answer with your partner…"
      : "Write your answer…";

  return (
    <div className="mt-6 space-y-3">
      {(isTruth || isDare) && (
        <span
          className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-bold uppercase tracking-[.14em] ${
            isDare ? "bg-[#f9e0d8] text-[#9d4438]" : "bg-[#e3eadc] text-[#556141]"
          }`}
        >
          {isDare ? "Dare prompt" : "Truth prompt"}
        </span>
      )}
      <label className="block">
        <span className="sr-only">Your answer</span>
        <textarea
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
          maxLength={2000}
          rows={4}
          placeholder={placeholder}
          className="w-full resize-y rounded-2xl border-2 border-[#efe2da] bg-[#fbf6f2] px-4 py-4 text-sm text-ink outline-none transition placeholder:text-muted/75 focus:border-coral focus:bg-white focus:ring-2 focus:ring-coral/15 disabled:cursor-not-allowed disabled:opacity-60"
        />
      </label>
      <p className="text-right text-xs text-muted">{value.length} / 2000</p>
    </div>
  );
}
