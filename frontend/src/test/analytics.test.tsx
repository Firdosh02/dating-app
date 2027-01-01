import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AnalyticsPage from "@/app/analytics/page";
import {
  getActivityTimeline,
  getAnalyticsOverview,
  getCoupleAnalytics,
  getGameAnalytics,
} from "@/lib/api/analytics";
import type {
  ActivityTimelineResponse,
  AnalyticsOverviewResponse,
  CoupleAnalyticsResponse,
  GameAnalyticsResponse,
} from "@/types/analytics";

vi.mock("@/components/AppNav", () => ({
  AppNav: () => <nav aria-label="Main navigation">Together navigation</nav>,
}));
vi.mock("@/lib/api/analytics", () => ({
  getAnalyticsOverview: vi.fn(),
  getCoupleAnalytics: vi.fn(),
  getGameAnalytics: vi.fn(),
  getActivityTimeline: vi.fn(),
}));

const overviewMock: AnalyticsOverviewResponse = {
  couple_id: "couple-1",
  date_range: { period: "30d", start_date: null, end_date: null },
  total_games_generated: 6,
  total_games_started: 5,
  total_games_completed: 4,
  total_questions_answered: 32,
  total_sessions_abandoned: 1,
  average_game_duration_seconds: 185,
  game_completion_rate: 80,
};

const coupleMock: CoupleAnalyticsResponse = {
  couple_id: "couple-1",
  couple_name: "Riley & Sam",
  date_range: { period: "30d", start_date: null, end_date: null },
  total_games_played_together: 4,
  total_questions_answered_together: 32,
  most_played_categories: [{ category: "couple_trivia", count: 4, percentage: 66.7 }],
  engagement_trends: [
    {
      date: "2026-12-28",
      games_started: 2,
      games_completed: 2,
      games_abandoned: 0,
      questions_answered: 16,
    },
    {
      date: "2026-12-29",
      games_started: 3,
      games_completed: 2,
      games_abandoned: 1,
      questions_answered: 16,
    },
  ],
  recent_shared_activity: [],
};

const gamesMock: GameAnalyticsResponse = {
  couple_id: "couple-1",
  date_range: { period: "30d", start_date: null, end_date: null },
  generated_count: 6,
  started_count: 5,
  completed_count: 4,
  abandoned_count: 1,
  average_session_duration_seconds: 185,
  completion_rate: 80,
  categories: [
    {
      category: "couple_trivia",
      games_generated: 4,
      games_started: 3,
      games_completed: 3,
      games_abandoned: 0,
      completion_rate: 100,
      average_duration_seconds: 180,
      share_percentage: 66.7,
    },
  ],
  participation: {
    total_sessions: 5,
    two_partner_sessions: 4,
    solo_sessions: 1,
    participation_rate: 80,
  },
  games_by_type: { couple_trivia: 4, truth_or_dare: 2 },
  generation_modes: { daily: 2, on_demand: 4 },
  guess_prediction_accuracy_percent: 75,
  truth_or_dare_completed_prompts: 3,
  truth_or_dare_passed_prompts: 1,
};

const activityMock: ActivityTimelineResponse = {
  couple_id: "couple-1",
  date_range: { period: "30d", start_date: null, end_date: null },
  items: [
    {
      id: "ev-1",
      event_type: "game_completed",
      created_at: "2026-12-29T10:00:00Z",
      game_id: "g-1",
      game_title: "Shared discoveries",
      game_category: "couple_trivia",
      session_id: "s-1",
      description: 'Completed "Shared discoveries" together',
      partner_name: "Riley",
      user_id: "u-1",
    },
  ],
  page: 1,
  page_size: 10,
  total: 12,
  total_pages: 2,
};

describe("Analytics dashboard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getAnalyticsOverview).mockResolvedValue(overviewMock);
    vi.mocked(getCoupleAnalytics).mockResolvedValue(coupleMock);
    vi.mocked(getGameAnalytics).mockResolvedValue(gamesMock);
    vi.mocked(getActivityTimeline).mockResolvedValue(activityMock);
  });

  it("renders loading skeleton initially and then overview, chart, categories, and activity", async () => {
    render(<AnalyticsPage />);
    expect(screen.getByRole("status", { name: /loading analytics/i })).toBeInTheDocument();

    expect(await screen.findByText("Riley & Sam", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("6")).toBeInTheDocument();
    expect(screen.getByText("32")).toBeInTheDocument();
    expect(screen.getByText("3m 5s")).toBeInTheDocument();
    expect(screen.getAllByText("80%")).toHaveLength(2);
    expect(screen.getByRole("img", { name: /engagement trend chart/i })).toBeInTheDocument();
    expect(screen.getByText("Couple Trivia")).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("daily: 2 · on demand: 4")).toBeInTheDocument();
    expect(screen.getByText('Completed "Shared discoveries" together')).toBeInTheDocument();
  });

  it("refetches all analytics endpoints when changing date filter", async () => {
    render(<AnalyticsPage />);
    await screen.findByText("32");

    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    await waitFor(() =>
      expect(getAnalyticsOverview).toHaveBeenCalledWith({ period: "7d" })
    );
    expect(getCoupleAnalytics).toHaveBeenCalledWith({ period: "7d" });
    expect(getGameAnalytics).toHaveBeenCalledWith({ period: "7d" });
    expect(getActivityTimeline).toHaveBeenCalledWith({ period: "7d", page: 1, page_size: 10 });
  });

  it("paginates the activity timeline", async () => {
    render(<AnalyticsPage />);
    await screen.findByText("Page 1 of 2");

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() =>
      expect(getActivityTimeline).toHaveBeenCalledWith({ period: "30d", page: 2, page_size: 10 })
    );
  });

  it("renders empty states gracefully when there is no data", async () => {
    vi.mocked(getAnalyticsOverview).mockResolvedValue({
      ...overviewMock,
      total_games_generated: 0,
      total_games_started: 0,
      total_games_completed: 0,
      total_questions_answered: 0,
      total_sessions_abandoned: 0,
      average_game_duration_seconds: null,
      game_completion_rate: 0,
    });
    vi.mocked(getCoupleAnalytics).mockResolvedValue({
      ...coupleMock,
      engagement_trends: [],
      most_played_categories: [],
    });
    vi.mocked(getGameAnalytics).mockResolvedValue({
      ...gamesMock,
      categories: [],
      participation: { total_sessions: 0, two_partner_sessions: 0, solo_sessions: 0, participation_rate: 0 },
    });
    vi.mocked(getActivityTimeline).mockResolvedValue({
      ...activityMock,
      items: [],
      total: 0,
      total_pages: 0,
    });

    render(<AnalyticsPage />);
    expect(
      await screen.findByText(/no session trends yet for this period/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/no games generated in this date range yet/i)).toBeInTheDocument();
    expect(screen.getByText(/no recorded activity yet for this period/i)).toBeInTheDocument();
  });

  it("renders error state and allows retrying", async () => {
    vi.mocked(getAnalyticsOverview).mockRejectedValueOnce(new Error("Analytics unavailable"));
    render(<AnalyticsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Analytics unavailable");

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("3m 5s")).toBeInTheDocument();
  });
});
