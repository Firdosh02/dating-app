"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Card, ErrorText } from "@/components/Ui";
import { ActivityTimeline } from "@/features/analytics/components/ActivityTimeline";
import { AnalyticsFilters } from "@/features/analytics/components/AnalyticsFilters";
import { AnalyticsOverview } from "@/features/analytics/components/AnalyticsOverview";
import { CategoryBreakdown } from "@/features/analytics/components/CategoryBreakdown";
import { EngagementChart } from "@/features/analytics/components/EngagementChart";
import {
  getActivityTimeline,
  getAnalyticsOverview,
  getCoupleAnalytics,
  getGameAnalytics,
} from "@/lib/api/analytics";
import type {
  ActivityTimelineResponse,
  AnalyticsOverviewResponse,
  AnalyticsPeriod,
  CoupleAnalyticsResponse,
  GameAnalyticsResponse,
} from "@/types/analytics";

function AnalyticsSkeleton() {
  return (
    <div role="status" aria-label="Loading analytics" className="mt-8 space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {Array.from({ length: 5 }).map((_, idx) => (
          <div
            key={idx}
            className="h-28 animate-pulse rounded-[1.5rem] border border-rose-100/80 bg-white/80 p-5"
          />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <div className="h-72 animate-pulse rounded-[1.6rem] border border-rose-100/80 bg-white/80" />
        <div className="h-72 animate-pulse rounded-[1.6rem] border border-rose-100/80 bg-white/80" />
      </div>
      <div className="h-56 animate-pulse rounded-[1.6rem] border border-rose-100/80 bg-white/80" />
    </div>
  );
}

export default function AnalyticsPage() {
  const [period, setPeriod] = useState<AnalyticsPeriod>("30d");
  const [page, setPage] = useState(1);
  const [overview, setOverview] = useState<AnalyticsOverviewResponse | null>(null);
  const [couple, setCouple] = useState<CoupleAnalyticsResponse | null>(null);
  const [games, setGames] = useState<GameAnalyticsResponse | null>(null);
  const [activity, setActivity] = useState<ActivityTimelineResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [activityLoading, setActivityLoading] = useState(false);
  const [error, setError] = useState("");

  const loadAnalytics = useCallback(async (selectedPeriod: AnalyticsPeriod) => {
    setLoading(true);
    setError("");
    try {
      const [overviewRes, coupleRes, gamesRes, activityRes] = await Promise.all([
        getAnalyticsOverview({ period: selectedPeriod }),
        getCoupleAnalytics({ period: selectedPeriod }),
        getGameAnalytics({ period: selectedPeriod }),
        getActivityTimeline({ period: selectedPeriod, page: 1, page_size: 10 }),
      ]);
      setOverview(overviewRes);
      setCouple(coupleRes);
      setGames(gamesRes);
      setActivity(activityRes);
      setPage(1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics(period);
  }, [period, loadAnalytics]);

  const handlePageChange = useCallback(
    async (nextPage: number) => {
      if (nextPage === page) return;
      setActivityLoading(true);
      try {
        const activityRes = await getActivityTimeline({
          period,
          page: nextPage,
          page_size: 10,
        });
        setActivity(activityRes);
        setPage(nextPage);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load activity page.");
      } finally {
        setActivityLoading(false);
      }
    },
    [page, period]
  );

  const handlePeriodChange = useCallback((nextPeriod: AnalyticsPeriod) => {
    setPeriod(nextPeriod);
  }, []);

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm text-coral">Insights together</p>
            <h1 className="mt-2 font-display text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
              Your analytics
            </h1>
            <p className="mt-3 text-muted">
              {couple
                ? `Real engagement insights for ${couple.couple_name}.`
                : "A quiet look at how you two connect over time."}
            </p>
          </div>
          <AnalyticsFilters period={period} onChange={handlePeriodChange} disabled={loading} />
        </div>

        {loading ? (
          <AnalyticsSkeleton />
        ) : error && !overview ? (
          <Card className="mt-8 max-w-xl">
            <ErrorText>{error}</ErrorText>
            <div className="mt-4 flex flex-wrap gap-4">
              <button
                type="button"
                onClick={() => void loadAnalytics(period)}
                className="text-sm font-semibold text-coral hover:underline"
              >
                Try again
              </button>
              <Link href="/dashboard" className="text-sm font-semibold text-ink hover:underline">
                Back to today →
              </Link>
            </div>
          </Card>
        ) : (
          overview &&
          couple &&
          games &&
          activity && (
            <div className="mt-8 space-y-6">
              {error && <ErrorText>{error}</ErrorText>}
              <AnalyticsOverview overview={overview} />
              <section aria-labelledby="multi-game-insights" className="rounded-[1.6rem] border border-rose-100/80 bg-white p-5 shadow-card sm:p-6">
                <p className="text-xs font-bold uppercase tracking-widest text-coral">Across your games</p>
                <h2 id="multi-game-insights" className="mt-1 font-display text-2xl font-semibold text-ink">Game details</h2>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <Insight label="Guess Your Partner accuracy" value={`${games.guess_prediction_accuracy_percent ?? 0}%`} />
                  <Insight label="Truth prompts completed" value={games.truth_or_dare_completed_prompts ?? 0} />
                  <Insight label="Truth or Dare passes" value={games.truth_or_dare_passed_prompts ?? 0} />
                  <Insight label="Generation modes" value={Object.entries(games.generation_modes ?? {}).map(([name, count]) => `${name.replaceAll("_", " ")}: ${count}`).join(" · ") || "No games yet"} />
                </div>
                <div className="mt-4 flex flex-wrap gap-2" aria-label="Games by type">{Object.entries(games.games_by_type ?? {}).map(([name, count]) => <span key={name} className="rounded-full bg-[#fbf6f2] px-3 py-1.5 text-xs font-semibold text-ink">{name.replaceAll("_", " ")} · {count}</span>)}</div>
              </section>
              <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
                <EngagementChart trends={couple.engagement_trends} />
                <CategoryBreakdown
                  categories={games.categories}
                  participation={games.participation}
                />
              </div>
              <ActivityTimeline
                activity={activity}
                onPageChange={handlePageChange}
                loading={activityLoading}
              />
            </div>
          )
        )}
      </main>
    </>
  );
}

function Insight({ label, value }: { label: string; value: string | number }) {
  return <div className="rounded-2xl bg-[#fbf6f2] p-4"><p className="text-xs text-muted">{label}</p><p className="mt-2 font-display text-xl font-semibold capitalize text-ink">{value}</p></div>;
}
