"use client";

import { Card } from "@/components/Ui";
import type { ActivityTimelineResponse } from "@/types/analytics";

type Props = {
  activity: ActivityTimelineResponse;
  onPageChange: (page: number) => void;
  loading?: boolean;
};

function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function badgeForEvent(eventType: string): string {
  return eventType.replaceAll("_", " ");
}

export function ActivityTimeline({ activity, onPageChange, loading = false }: Props) {
  return (
    <Card>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.14em] text-coral">Recent activity</p>
          <h2 className="mt-2 font-display text-2xl font-semibold text-ink">Shared timeline</h2>
        </div>
        <p className="text-xs text-muted">
          {activity.total} {activity.total === 1 ? "event" : "events"}
        </p>
      </div>

      {!activity.items.length ? (
        <div className="mt-6 rounded-2xl border border-dashed border-rose-200 px-6 py-10 text-center text-sm text-muted">
          No recorded activity yet for this period.
        </div>
      ) : (
        <ul className="mt-6 divide-y divide-rose-100/70">
          {activity.items.map((item) => (
            <li key={item.id} className="flex flex-col gap-1 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <p className="font-medium text-ink">{item.description}</p>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                  <span className="rounded-full bg-[#f6e7df] px-2.5 py-0.5 font-semibold text-[#9d5348]">
                    {badgeForEvent(item.event_type)}
                  </span>
                  {item.game_category && (
                    <span>{item.game_category.replaceAll("_", " ")}</span>
                  )}
                  {item.partner_name && <span>· {item.partner_name}</span>}
                </div>
              </div>
              <time dateTime={item.created_at} suppressHydrationWarning className="shrink-0 text-xs text-muted">
                {formatTimestamp(item.created_at)}
              </time>
            </li>
          ))}
        </ul>
      )}

      {activity.total_pages > 1 && (
        <div className="mt-5 flex items-center justify-between border-t border-rose-100/80 pt-4 text-sm">
          <button
            type="button"
            disabled={loading || activity.page <= 1}
            onClick={() => onPageChange(activity.page - 1)}
            className="rounded-full border border-rose-200 px-4 py-1.5 font-medium text-ink transition hover:bg-[#faf0eb] disabled:cursor-not-allowed disabled:opacity-45"
          >
            Previous
          </button>
          <span className="text-xs text-muted">
            Page {activity.page} of {activity.total_pages}
          </span>
          <button
            type="button"
            disabled={loading || activity.page >= activity.total_pages}
            onClick={() => onPageChange(activity.page + 1)}
            className="rounded-full border border-rose-200 px-4 py-1.5 font-medium text-ink transition hover:bg-[#faf0eb] disabled:cursor-not-allowed disabled:opacity-45"
          >
            Next
          </button>
        </div>
      )}
    </Card>
  );
}
