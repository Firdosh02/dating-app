import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/page";
import DashboardPage from "@/app/dashboard/page";
import GameDetailPage from "@/app/games/[gameId]/page";
import LiveGamePage from "@/app/games/session/[sessionId]/page";
import GameResultsPage from "@/app/games/session/[sessionId]/results/page";
import HistoryPage from "@/app/history/page";
import { getCouple } from "@/lib/api/couples";
import { createGameSession, generateDailyGame, generateGame, getActiveSessions, getDailyGame, getGame, getGameTypes, getHistory, getSessionResults } from "@/lib/api/games";
import { getMe } from "@/lib/api/users";

const { hookResult, routerPush } = vi.hoisted(() => ({ hookResult: vi.fn(), routerPush: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
  useRouter: () => ({ push: routerPush, replace: vi.fn() }),
  useParams: () => ({ gameId: "game-1", sessionId: "session-1" }),
}));
vi.mock("@/components/AppNav", () => ({ AppNav: () => <nav aria-label="Main navigation">Together navigation</nav> }));
vi.mock("@/lib/api/couples", () => ({ getCouple: vi.fn() }));
vi.mock("@/lib/api/users", () => ({ getMe: vi.fn() }));
vi.mock("@/lib/api/games", () => ({
  getGameTypes: vi.fn(), generateGame: vi.fn(), getActiveSessions: vi.fn(),
  getDailyGame: vi.fn(), generateDailyGame: vi.fn(), getHistory: vi.fn(), getGame: vi.fn(),
  createGameSession: vi.fn(), getGameSession: vi.fn(), getSessionResults: vi.fn(),
}));
vi.mock("@/hooks/useGameSession", () => ({ useGameSession: hookResult }));
vi.mock("@/features/calls/CallProvider", () => ({
  useCall: () => ({
    currentUserId: "u1",
    activeCall: null,
    mediaState: "idle",
    isMuted: false,
    isExpanded: false,
    durationSeconds: 0,
    error: "",
    micError: "",
    busy: false,
    partnerReconnecting: false,
    startOutgoingCall: vi.fn(),
    acceptIncomingCall: vi.fn(),
    declineIncomingCall: vi.fn(),
    cancelOutgoingCall: vi.fn(),
    hangUpCall: vi.fn(),
    toggleMute: vi.fn(),
    setExpanded: vi.fn(),
    clearError: vi.fn(),
    cleanupOnLogout: vi.fn(),
    syncActiveCall: vi.fn(),
  }),
}));

const gameTypes = [
  { game_type: "couple_trivia" as const, name: "Couple Trivia", mechanics: "Answer the same questions." },
  { game_type: "would_you_rather" as const, name: "Would You Rather", mechanics: "Choose between two scenarios." },
  { game_type: "this_or_that" as const, name: "This or That", mechanics: "Pick your preference." },
  { game_type: "guess_your_partner" as const, name: "Guess Your Partner", mechanics: "Predict your partner." },
  { game_type: "truth_or_dare" as const, name: "Truth or Dare", mechanics: "Choose truth or dare." },
];
const couple = { id: "couple-1", name: "Our space", members: [{ id: "u1", display_name: "Riley", email: "r@example.com", joined_at: "2026-01-01" }] };
const game = { id: "game-1", title: "Shared discoveries", description: "A playful game for two people.", category: "couple_trivia", game_type: "couple_trivia" as const, game_date: "2026-12-29", generation_type: "daily" as const, generation_status: "ready", status: "ready", estimated_duration: 8, generation_metadata: {}, questions: [{ id: "q1", question_text: "Which weekend sounds best?", question_type: "this_or_that", options: ["Quiet", "Adventure"], position: 1 }] };
const liveSession = { id: "session-1", game_id: "game-1", couple_id: "couple-1", status: "waiting" as const, current_position: 1, question_count: 1, started_at: null, completed_at: null, participants: [{ user_id: "u1", display_name: "Riley", ready: false }, { user_id: "u2", display_name: "Sam", ready: false }], game_type: "couple_trivia" as const, expected_action: "answer", current_question: game.questions[0], own_answer_submitted: false, partner_answer_submitted: false, revealed_answers: null };

describe("TogetherAI game UI", () => {
  beforeEach(() => {
    vi.mocked(getMe).mockResolvedValue({ id: "u1", email: "r@example.com", display_name: "Riley", interests: [] });
    vi.mocked(getCouple).mockResolvedValue(couple);
    vi.mocked(getGameTypes).mockResolvedValue(gameTypes);
    vi.mocked(getActiveSessions).mockResolvedValue([]);
    vi.mocked(generateGame).mockResolvedValue(game);
    vi.mocked(getDailyGame).mockRejectedValue(new Error("No daily game has been generated"));
    vi.mocked(getHistory).mockResolvedValue([]);
    vi.mocked(generateDailyGame).mockResolvedValue(game);
    vi.mocked(getGame).mockResolvedValue(game);
    vi.mocked(createGameSession).mockResolvedValue(liveSession);
    vi.mocked(getSessionResults).mockResolvedValue({ ...liveSession, status: "completed", answers: [] });
    hookResult.mockReturnValue({ session: liveSession, status: "connected", error: "", submitting: false, partnerConnected: true, startGame: vi.fn(), submitAnswer: vi.fn(), submitTruthDare: vi.fn(), nextQuestion: vi.fn(), reconnect: vi.fn(), refresh: vi.fn() });
    routerPush.mockReset();
  });

  it("renders the welcome page and entry points", () => {
    render(<HomePage />);
    expect(screen.getByRole("heading", { name: /make every day a little more together/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /get started/i })).toHaveAttribute("href", "/register");
  });

  it("loads dashboard empty state, generates a daily game, and exposes play link", async () => {
    render(<DashboardPage />);
    expect(await screen.findByRole("heading", { name: /a new game, made for you two/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /generate today’s game/i }));
    expect(await screen.findByRole("heading", { name: "Shared discoveries" })).toBeInTheDocument();
    expect(generateDailyGame).toHaveBeenCalledWith("couple-1");
    expect(screen.getByRole("link", { name: /play today’s game/i })).toHaveAttribute("href", "/games/game-1");
  });

  it("loads game preview with how-to-play and creates a real session when both partners start", async () => {
    render(<GameDetailPage />);
    expect(await screen.findByRole("heading", { name: "Shared discoveries" })).toBeInTheDocument();
    expect(screen.getByText("Game preview")).toBeInTheDocument();
    expect(screen.getByText("How to play")).toBeInTheDocument();
    expect(screen.getByText("Which weekend sounds best?")).toBeInTheDocument();
    expect(screen.getByText("Adventure")).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /play this together/i }));
    await waitFor(() => expect(createGameSession).toHaveBeenCalledWith("game-1"));
    expect(routerPush).toHaveBeenCalledWith("/games/session/session-1");
    expect(getGame).toHaveBeenCalledWith("game-1");
  });

  it("shows game history returned by the API", async () => {
    vi.mocked(getHistory).mockResolvedValue([game]);
    render(<HistoryPage />);
    expect(await screen.findByRole("heading", { name: "Shared discoveries" })).toBeInTheDocument();
    await waitFor(() => expect(getHistory).toHaveBeenCalledWith("couple-1", 100, 0));
  });

  it("renders the waiting room with both partners and the ready action", async () => {
    render(<LiveGamePage />);
    expect(await screen.findByRole("heading", { name: "Shared discoveries" })).toBeInTheDocument();
    expect(screen.getByText("Riley · you")).toBeInTheDocument();
    expect(screen.getAllByText("Sam")).toHaveLength(2);
    expect(screen.getByText("Connected with you")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /i’m ready to play/i })).toBeEnabled();
  });

  it("renders the active question as radio cards, disables submit until selected, and sends only the selected answer", async () => {
    const submitAnswer = vi.fn();
    hookResult.mockReturnValue({
      session: { ...liveSession, status: "active", current_question: game.questions[0] },
      status: "connected", error: "", submitting: false, partnerConnected: true,
      startGame: vi.fn(), submitAnswer, nextQuestion: vi.fn(), reconnect: vi.fn(), refresh: vi.fn(),
    });
    render(<LiveGamePage />);
    const submitBtn = await screen.findByRole("button", { name: /submit answer/i });
    expect(submitBtn).toBeDisabled();
    const choice = screen.getByRole("radio", { name: /adventure/i });
    fireEvent.click(choice);
    expect(choice).toHaveAttribute("aria-checked", "true");
    expect(submitBtn).toBeEnabled();
    fireEvent.click(submitBtn);
    expect(submitAnswer).toHaveBeenCalledWith("q1", "Adventure", undefined);
    expect(screen.queryByText("Quiet", { selector: "p" })).not.toBeInTheDocument();
  });

  it("shows waiting-for-partner state after submission before reveal", async () => {
    hookResult.mockReturnValue({
      session: { ...liveSession, status: "active", own_answer_submitted: true, partner_answer_submitted: false, revealed_answers: null },
      status: "connected", error: "", submitting: false, partnerConnected: true,
      startGame: vi.fn(), submitAnswer: vi.fn(), nextQuestion: vi.fn(), reconnect: vi.fn(), refresh: vi.fn(),
    });
    render(<LiveGamePage />);
    expect(await screen.findByText(/waiting for your partner/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /submit answer/i })).not.toBeInTheDocument();
  });

  it("shows answers only when the backend provides a reveal", async () => {
    const nextQuestion = vi.fn();
    hookResult.mockReturnValue({
      session: { ...liveSession, status: "active", own_answer_submitted: true, partner_answer_submitted: true, revealed_answers: [{ user_id: "u1", answer: { value: "Quiet" } }, { user_id: "u2", answer: { value: "Adventure" } }] },
      status: "connected", error: "", submitting: false, partnerConnected: true,
      startGame: vi.fn(), submitAnswer: vi.fn(), nextQuestion, reconnect: vi.fn(), refresh: vi.fn(),
    });
    render(<LiveGamePage />);
    expect(await screen.findByText("You both answered")).toBeInTheDocument();
    expect(screen.getByText("Quiet")).toBeInTheDocument();
    expect(screen.getByText("Adventure")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /finish game/i }));
    expect(nextQuestion).toHaveBeenCalledOnce();
  });

  it("renders a text answer for truth and dare questions", async () => {
    const submitAnswer = vi.fn();
    hookResult.mockReturnValue({
      session: { ...liveSession, status: "active", current_question: { ...game.questions[0], question_type: "truth", options: [] } },
      status: "connected", error: "", submitting: false, partnerConnected: false,
      startGame: vi.fn(), submitAnswer, nextQuestion: vi.fn(), reconnect: vi.fn(), refresh: vi.fn(),
    });
    render(<LiveGamePage />);
    expect(await screen.findByText("Truth prompt")).toBeInTheDocument();
    const answer = screen.getByRole("textbox", { name: "Your answer" });
    fireEvent.change(answer, { target: { value: "A favorite memory" } });
    fireEvent.click(screen.getByRole("button", { name: /submit answer/i }));
    expect(submitAnswer).toHaveBeenCalledWith("q1", "A favorite memory", undefined);
  });

  it("loads completed results returned by the backend", async () => {
    vi.mocked(getSessionResults).mockResolvedValue({ ...liveSession, status: "completed", answers: [{ question_id: "q1", user_id: "u1", answer: { value: "Quiet" } }, { question_id: "q1", user_id: "u2", answer: { value: "Adventure" } }] });
    render(<GameResultsPage />);
    expect(await screen.findByRole("heading", { name: /you made it through together/i })).toBeInTheDocument();
    expect(screen.getByText("Quiet")).toBeInTheDocument();
    expect(screen.getByText("Adventure")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /play this game again/i })).toHaveAttribute("href", "/games/game-1");
  });
});
