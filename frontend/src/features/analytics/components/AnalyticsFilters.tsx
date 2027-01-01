"use client";

import type { AnalyticsPeriod } from "@/types/analytics";

const PERIOD_OPTIONS: { value: AnalyticsPeriod; label: string }[] = [
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "all", label: "All time" },
];

type Props = {
  period: AnalyticsPeriod;
  onChange: (period: AnalyticsPeriod) => void;
  disabled?: boolean;
};

export function AnalyticsFilters({ period, onChange, disabled = false }: Props) {
  return (
    <div
      role="group"
      aria-label="Date range filter"
      className="inline-flex flex-wrap gap-2 rounded-full border border-rose-100 bg-white p-1.5 shadow-sm"
    >
      {PERIOD_OPTIONS.map((option) => {
        const active = period === option.value;
        return (
          <button
            key={option.value}
            type="button"
            disabled={disabled}
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={`rounded-full px-4 py-2 text-xs font-semibold transition sm:text-sm ${
              active
                ? "bg-ink text-white shadow-sm"
                : "text-muted hover:bg-[#faf0eb] hover:text-ink"
            } disabled:cursor-not-allowed disabled:opacity-60`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
