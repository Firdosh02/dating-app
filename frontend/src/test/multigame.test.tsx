import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import GamesPage from "@/app/games/page";
import { MechanicRound } from "@/features/gameplay/components/MechanicRound";
import { GameResults } from "@/features/gameplay/components/GameResults";
import { generateGame, getActiveSessions, getGameTypes } from "@/lib/api/games";
import type { Game, GameSession, User } from "@/types/api";

const { routerPush } = vi.hoisted(() => ({ routerPush: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/games",
  useRouter: () => ({ push: routerPush, replace: vi.fn() }),
}));
vi.mock("@/components/AppNav", () => ({ AppNav: () => <nav>Nav</nav> }));
vi.mock("@/lib/api/games", () => ({
  getGameTypes: vi.fn(),
  getActiveSessions: vi.fn(),
  generateGame: vi.fn(),
}));

const user: User = { id: "u1", email: "r@example.com", display_name: "Riley", interests: [] };
const allTypes = [
  { game_type: "couple_trivia" as const, name: "Couple Trivia", mechanics: "Answer trivia together." },
  { game_type: "would_you_rather" as const, name: "Would You Rather", mechanics: "Pick one of two scenarios." },
  { game_type: "this_or_that" as const, name: "This or That", mechanics: "Choose your preference." },
  { game_type: "guess_your_partner" as const, name: "Guess Your Partner", mechanics: "Predict your partner." },
  { game_type: "truth_or_dare" as const, name: "Truth or Dare", mechanics: "Choose truth or dare." },
];

function makeGame(game_type: Game["game_type"]): Game {
  return {
    id: `g-${game_type}`,
    title: `Game ${game_type}`,
    description: "Test game",
    category: game_type,
    game_type,
    game_date: null,
    generation_type: "on_demand",
    generation_status: "ready",
    status: "ready",
    estimated_duration: 6,
    generation_metadata: {},
    questions: [
      {
        id: "q1",
        question_text: "Pick one",
        question_type: "multiple_choice",
        options: ["Option One", "Option Two"],
        position: 1,
      },
    ],
  };
}

function makeSession(overrides: Partial<GameSession>): GameSession {
  return {
    id: "s1",
    game_id: "g1",
    couple_id: "c1",
    status: "active",
    current_position: 1,
    question_count: 5,
    started_at: "2026-12-29T10:00:00Z",
    completed_at: null,
    participants: [
      { user_id: "u1", display_name: "Riley", ready: true },
      { user_id: "u2", display_name: "Sam", ready: true },
    ],
    game_type: "couple_trivia",
    expected_action: "answer",
    current_question: {
      id: "q1",
      question_text: "Pick one",
      question_type: "multiple_choice",
      options: ["Option One", "Option Two"],
      position: 1,
    },
    own_answer_submitted: false,
    partner_answer_submitted: false,
    revealed_answers: null,
    ...overrides,
  };
}

describe("Multi-game frontend integration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getGameTypes).mockResolvedValue(allTypes);
    vi.mocked(getActiveSessions).mockResolvedValue([]);
    vi.mocked(generateGame).mockResolvedValue(makeGame("couple_trivia"));
  });

  it("discovers all five game types, filters, and generates with Idempotency-Key", async () => {
    render(<GamesPage />);
    expect(await screen.findByRole("heading", { name: "Couple Trivia" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Truth or Dare" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Would You Rather" }));
    expect(screen.queryByRole("heading", { name: "Couple Trivia" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Would You Rather" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /play now/i }));
    await waitFor(() => expect(generateGame).toHaveBeenCalledTimes(1));
    const [type, key] = vi.mocked(generateGame).mock.calls[0];
    expect(type).toBe("would_you_rather");
    expect(typeof key).toBe("string");
    expect(key.length).toBeGreaterThanOrEqual(8);
    expect(routerPush).toHaveBeenCalledWith("/games/g-couple_trivia");
  });

  it("reuses the same Idempotency-Key when retrying a failed generation", async () => {
    vi.mocked(generateGame)
      .mockRejectedValueOnce(new Error("Temporary error"))
      .mockResolvedValueOnce(makeGame("couple_trivia"));
    render(<GamesPage />);
    await screen.findByRole("heading", { name: "Couple Trivia" });

    fireEvent.click(screen.getAllByRole("button", { name: /play now/i })[0]);
    expect(await screen.findByRole("alert")).toHaveTextContent("Temporary error");

    fireEvent.click(screen.getAllByRole("button", { name: /play now/i })[0]);
    await waitFor(() => expect(generateGame).toHaveBeenCalledTimes(2));
    expect(vi.mocked(generateGame).mock.calls[0][1]).toBe(vi.mocked(generateGame).mock.calls[1][1]);
  });

  it("joins partner's existing waiting room instead of generating a duplicate game", async () => {
    vi.mocked(getActiveSessions).mockResolvedValue([
      {
        session_id: "existing-room-123",
        game_id: "g-couple_trivia",
        game_title: "Couple Trivia: adventure (#1)",
        game_type: "couple_trivia",
        generation_type: "on_demand",
        status: "waiting",
        participant_count: 1,
        partner_waiting: true,
        room_code: "EXISTING",
      },
    ]);
    render(<GamesPage />);
    expect(await screen.findByText(/your partner is waiting/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^join room/i }));
    await waitFor(() => expect(routerPush).toHaveBeenCalledWith("/games/session/existing-room-123"));
    expect(generateGame).not.toHaveBeenCalled();
  });

  it("handles Guess Your Partner prediction role and actual role", () => {
    const onAnswer = vi.fn();
    const g = makeGame("guess_your_partner");
    render(
      <MechanicRound
        game={g}
        session={makeSession({ game_type: "guess_your_partner", expected_action: "prediction" })}
        user={user}
        submitting={false}
        socketConnected={true}
        onAnswer={onAnswer}
        onTruthDare={vi.fn()}
        onNext={vi.fn()}
      />
    );
    expect(screen.getByText(/predict which answer your partner will choose/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: /option one/i }));
    fireEvent.click(screen.getByRole("button", { name: /submit prediction/i }));
    expect(onAnswer).toHaveBeenCalledWith("q1", "Option One", "prediction");
  });

  it("handles Truth or Dare selection, private prompt response, and pass", () => {
    const onTruthDare = vi.fn().mockResolvedValue(undefined);
    const g = makeGame("truth_or_dare");
    const { rerender } = render(
      <MechanicRound
        game={g}
        session={makeSession({
          game_type: "truth_or_dare",
          expected_action: "truth_or_dare",
          current_question: { id: "q1", question_text: "Your turn", question_type: "truth_or_dare", options: [], position: 1 },
        })}
        user={user}
        submitting={false}
        socketConnected={true}
        onAnswer={vi.fn()}
        onTruthDare={onTruthDare}
        onNext={vi.fn()}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: "Truth" }));
    expect(onTruthDare).toHaveBeenCalledWith("truth");

    fireEvent.click(screen.getByRole("button", { name: /pass this turn/i }));
    expect(onTruthDare).toHaveBeenCalledWith("pass");

    rerender(
      <MechanicRound
        game={g}
        session={makeSession({
          game_type: "truth_or_dare",
          expected_action: "truth_or_dare",
          current_question: {
            id: "q1",
            question_text: "Your turn",
            question_type: "truth_or_dare",
            options: [],
            position: 1,
            content: { selected: "truth", prompt: "Share a favorite memory." },
          },
        })}
        user={user}
        submitting={false}
        socketConnected={true}
        onAnswer={vi.fn()}
        onTruthDare={onTruthDare}
        onNext={vi.fn()}
      />
    );
    expect(screen.getByText("Share a favorite memory.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Your response"), { target: { value: "Beach sunset" } });
    fireEvent.click(screen.getByRole("button", { name: /submit truth/i }));
    expect(onTruthDare).toHaveBeenCalledWith("respond", "Beach sunset");
  });

  it("renders backend-computed results for Guess Your Partner and Truth or Dare", () => {
    const gGuess = makeGame("guess_your_partner");
    const { rerender } = render(
      <GameResults
        game={gGuess}
        result={{
          ...makeSession({ game_type: "guess_your_partner", status: "completed", completed_at: "2026-12-29T10:02:00Z" }),
          answers: [],
          results: { correct_predictions: 4, prediction_accuracy_percent: 80, total_score: 4 },
        }}
      />
    );
    expect(screen.getByText("Correct predictions")).toBeInTheDocument();
    expect(screen.getByText("80%")).toBeInTheDocument();

    rerender(
      <GameResults
        game={makeGame("truth_or_dare")}
        result={{
          ...makeSession({ game_type: "truth_or_dare", status: "completed", completed_at: "2026-12-29T10:02:00Z" }),
          answers: [],
          results: { completed_prompts: 3, passed_prompts: 2, participating_turns: 5 },
        }}
      />
    );
    expect(screen.getByText("Completed prompts")).toBeInTheDocument();
    expect(screen.getByText("Passed prompts")).toBeInTheDocument();
  });
});
