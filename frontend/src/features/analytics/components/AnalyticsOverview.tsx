"use client";

import type { AnalyticsOverviewResponse } from "@/types/analytics";

function formatDuration(seconds: number | null): string {
  if (seconds === null || Number.isNaN(seconds)) return "—";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  const mins = Math.floor(seconds / 60);
  const rem = Math.round(seconds % 60);
  return rem > 0 ? `${mins}m ${rem}s` : `${mins}m`;
}

type Props = {
  overview: AnalyticsOverviewResponse;
};

export function AnalyticsOverview({ overview }: Props) {
  const stats = [
    {
      label: "Games generated",
      value: String(overview.total_games_generated),
      sub: `${overview.total_games_started} started`,
      accent: "bg-[#f6e7df]",
    },
    {
      label: "Games completed",
      value: String(overview.total_games_completed),
      sub: `${overview.total_sessions_abandoned} ended early`,
      accent: "bg-[#e9ebdf]",
    },
    {
      label: "Questions answered",
      value: String(overview.total_questions_answered),
      sub: "shared responses",
      accent: "bg-white",
    },
    {
      label: "Average duration",
      value: formatDuration(overview.average_game_duration_seconds),
      sub: "per completed game",
      accent: "bg-white",
    },
    {
      label: "Completion rate",
      value: `${overview.game_completion_rate.toFixed(overview.game_completion_rate % 1 === 0 ? 0 : 1)}%`,
      sub: "of started sessions",
      accent: "bg-white",
    },
  ];

  return (
    <section aria-label="Analytics overview" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {stats.map((stat) => (
        <article
          key={stat.label}
          className={`rounded-[1.5rem] border border-rose-100/80 p-5 shadow-card ${stat.accent}`}
        >
          <p className="text-xs font-bold uppercase tracking-[.12em] text-muted">{stat.label}</p>
          <p className="mt-3 font-display text-3xl font-semibold text-ink">{stat.value}</p>
          <p className="mt-1 text-xs text-muted">{stat.sub}</p>
        </article>
      ))}
    </section>
  );
}
