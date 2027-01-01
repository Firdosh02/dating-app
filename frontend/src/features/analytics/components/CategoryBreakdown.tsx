"use client";

import { Card } from "@/components/Ui";
import type { GameCategoryBreakdown, GameParticipationStats } from "@/types/analytics";

type Props = {
  categories: GameCategoryBreakdown[];
  participation: GameParticipationStats;
};

function labelForCategory(category: string): string {
  return category.replaceAll("_", " ").replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function CategoryBreakdown({ categories, participation }: Props) {
  return (
    <Card>
      <p className="text-xs font-bold uppercase tracking-[.14em] text-coral">Game categories</p>
      <h2 className="mt-2 font-display text-2xl font-semibold text-ink">What you play most</h2>

      {!categories.length ? (
        <div className="mt-6 rounded-2xl border border-dashed border-rose-200 px-6 py-8 text-center text-sm text-muted">
          No games generated in this date range yet.
        </div>
      ) : (
        <ul className="mt-6 space-y-4">
          {categories.map((cat) => (
            <li key={cat.category} className="space-y-1.5">
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="font-semibold text-ink">{labelForCategory(cat.category)}</span>
                <span className="text-xs text-muted">
                  {cat.games_generated} {cat.games_generated === 1 ? "game" : "games"} ·{" "}
                  {cat.games_completed} completed ({cat.share_percentage}%)
                </span>
              </div>
              <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#f5ebe6]">
                <div
                  className="h-full rounded-full bg-coral transition-all"
                  style={{ width: `${Math.min(100, Math.max(4, cat.share_percentage))}%` }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-6 grid grid-cols-2 gap-3 border-t border-rose-100/80 pt-5">
        <div className="rounded-2xl bg-[#fffaf7] p-3">
          <p className="text-xs text-muted">Played together</p>
          <p className="mt-1 font-display text-xl font-semibold text-ink">
            {participation.two_partner_sessions}
          </p>
        </div>
        <div className="rounded-2xl bg-[#fffaf7] p-3">
          <p className="text-xs text-muted">Participation rate</p>
          <p className="mt-1 font-display text-xl font-semibold text-ink">
            {participation.participation_rate}%
          </p>
        </div>
      </div>
    </Card>
  );
}
