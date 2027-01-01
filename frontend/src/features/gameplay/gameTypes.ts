export type GameCategory =
  | "would_you_rather"
  | "couple_trivia"
  | "guess_your_partner"
  | "truth_or_dare"
  | "this_or_that";

export type GameTypeMeta = {
  category: GameCategory;
  label: string;
  tagline: string;
  steps: string[];
  questionPrompt: string;
  submitLabel: string;
  waitingTitle: string;
  waitingDetail: string;
  revealHeading: string;
  mechanicNote?: string;
};

export const GAME_TYPE_META: Record<GameCategory, GameTypeMeta> = {
  couple_trivia: {
    category: "couple_trivia",
    label: "Couple Trivia",
    tagline: "Answer multiple-choice questions together and compare picks.",
    steps: [
      "Click Play this together to open a shared game room.",
      "Both partners mark themselves ready to start Question 1.",
      "Select one answer card per question and click Submit answer.",
      "Answers stay hidden until both of you submit, then reveal together.",
    ],
    questionPrompt: "Select one option below, then click Submit answer.",
    submitLabel: "Submit answer",
    waitingTitle: "Waiting for your partner...",
    waitingDetail: "Your answer is saved. Both answers will reveal as soon as your partner submits.",
    revealHeading: "You both answered",
  },
  would_you_rather: {
    category: "would_you_rather",
    label: "Would You Rather",
    tagline: "Pick between two playful alternatives and see where you match.",
    steps: [
      "Open the shared room and wait for your partner to join.",
      "Both partners tap I’m ready to play to begin.",
      "Choose one of the two alternatives and submit your pick.",
      "Compare your choices together once both answers are revealed.",
    ],
    questionPrompt: "Choose one of the two alternatives below.",
    submitLabel: "Submit answer",
    waitingTitle: "Waiting for your partner...",
    waitingDetail: "Your choice is locked in privately until your partner chooses too.",
    revealHeading: "You both chose",
  },
  this_or_that: {
    category: "this_or_that",
    label: "This or That",
    tagline: "Quick two-option preference rounds built for fun debates.",
    steps: [
      "Start a shared room and invite your partner in.",
      "Both partners confirm they’re ready to begin.",
      "Pick your preference between the two cards and submit.",
      "See whether you matched when both answers reveal side by side.",
    ],
    questionPrompt: "Pick this or that below, then submit.",
    submitLabel: "Submit answer",
    waitingTitle: "Waiting for your partner...",
    waitingDetail: "Hang tight—your partner’s pick will appear once they submit.",
    revealHeading: "This or That reveal",
  },
  guess_your_partner: {
    category: "guess_your_partner",
    label: "Guess Your Partner",
    tagline: "Predict your partner’s pick and compare your answers together.",
    steps: [
      "Open a shared session and both mark ready to start.",
      "Choose the option you predict fits best and submit.",
      "Answers remain private until both partners submit.",
      "Reveal both answers together and talk through what you guessed.",
    ],
    questionPrompt: "Predict your partner’s answer, then click Submit answer.",
    submitLabel: "Submit guess",
    waitingTitle: "Waiting for your partner...",
    waitingDetail: "Your guess is saved privately until your partner submits theirs.",
    revealHeading: "Both picks revealed",
    mechanicNote:
      "Note: The backend currently stores one answer per partner per round with simultaneous reveal (not a separate two-step guess-then-actual form).",
  },
  truth_or_dare: {
    category: "truth_or_dare",
    label: "Truth or Dare",
    tagline: "Share honest truths or playful dares written just for you two.",
    steps: [
      "Open a shared room and both mark ready.",
      "Read whether the round is a Truth or a Dare prompt.",
      "Write your response or describe how you completed the dare, then submit.",
      "Once both partners respond, both answers reveal together.",
    ],
    questionPrompt: "Write your response below, then click Submit answer.",
    submitLabel: "Submit answer",
    waitingTitle: "Waiting for your partner...",
    waitingDetail: "Your response is saved. You’ll see both once your partner finishes.",
    revealHeading: "Truth or Dare responses",
    mechanicNote:
      "Note: Each generated prompt is assigned Truth or Dare by the backend rather than letting you switch prompt types mid-round.",
  },
};

export function getGameTypeMeta(category: string | undefined | null): GameTypeMeta {
  if (category && category in GAME_TYPE_META) {
    return GAME_TYPE_META[category as GameCategory];
  }
  const safe = category ?? "couple_trivia";
  return {
    category: "couple_trivia",
    label: safe.replaceAll("_", " ").replace(/\b\w/g, (ch) => ch.toUpperCase()),
    tagline: "Answer each question privately, then reveal your responses together.",
    steps: [
      "Click Play this together to open a shared game room.",
      "Both partners mark themselves ready.",
      "Submit your answer to each question.",
      "Reveal both answers together and move to the next question.",
    ],
    questionPrompt: "Answer below, then click Submit answer.",
    submitLabel: "Submit answer",
    waitingTitle: "Waiting for your partner...",
    waitingDetail: "Your answer is saved until your partner submits theirs.",
    revealHeading: "You both answered",
  };
}
