"use client";

import { useCallback, useEffect, useState } from "react";
import { PhoneIncoming, PhoneMissed, PhoneOff, PhoneOutgoing } from "lucide-react";
import { AppNav } from "@/components/AppNav";
import { Card, ErrorText, Spinner } from "@/components/Ui";
import { CallButton } from "@/features/calls/components/CallButton";
import { formatCallDuration } from "@/features/calls/components/CallOverlay";
import { useCall } from "@/features/calls/CallProvider";
import { getCallAnalytics, getCallHistory } from "@/lib/api/calls";
import type { CallAnalyticsSummary, CallHistoryFilter, CallHistoryResponse, CallRecord } from "@/types/calls";

const FILTERS: { id: CallHistoryFilter; label: string }[] = [
  { id: "all", label: "All calls" },
  { id: "incoming", label: "Incoming" },
  { id: "outgoing", label: "Outgoing" },
  { id: "missed", label: "Missed" },
  { id: "declined", label: "Declined" },
];

function CallIcon({ call, currentUserId }: { call: CallRecord; currentUserId: string | null }) {
  if (call.status === "missed") return <PhoneMissed className="h-4 w-4 text-amber-700" />;
  if (call.status === "declined") return <PhoneOff className="h-4 w-4 text-red-700" />;
  if (currentUserId && call.caller_id === currentUserId) {
    return <PhoneOutgoing className="h-4 w-4 text-coral" />;
  }
  return <PhoneIncoming className="h-4 w-4 text-emerald-700" />;
}

export default function CallsHistoryPage() {
  const { currentUserId } = useCall();
  const [filter, setFilter] = useState<CallHistoryFilter>("all");
  const [page, setPage] = useState(1);
  const [history, setHistory] = useState<CallHistoryResponse | null>(null);
  const [analytics, setAnalytics] = useState<CallAnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async (selectedFilter: CallHistoryFilter, selectedPage: number) => {
    setLoading(true);
    setError("");
    try {
      const [histRes, statsRes] = await Promise.all([
        getCallHistory({ filter: selectedFilter, page: selectedPage, page_size: 15 }),
        getCallAnalytics().catch(() => null),
      ]);
      setHistory(histRes);
      if (statsRes) setAnalytics(statsRes);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load call history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(filter, page);
  }, [filter, page, load]);

  return (
    <>
      <AppNav />
      <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8 sm:py-12">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm text-coral">Voice together</p>
            <h1 className="mt-2 font-display text-4xl font-semibold text-ink sm:text-5xl">
              Call history.
            </h1>
            <p className="mt-3 text-muted">
              Call your partner anytime—even while playing a game together.
            </p>
          </div>
          <CallButton />
        </div>

        {analytics && (
          <section className="mt-7 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card className="p-4 sm:p-5">
              <p className="text-xs text-muted">Total calls</p>
              <p className="mt-1 font-display text-2xl font-semibold text-ink">{analytics.total_calls}</p>
            </Card>
            <Card className="p-4 sm:p-5">
              <p className="text-xs text-muted">Completed</p>
              <p className="mt-1 font-display text-2xl font-semibold text-ink">{analytics.completed_calls}</p>
            </Card>
            <Card className="p-4 sm:p-5">
              <p className="text-xs text-muted">Missed</p>
              <p className="mt-1 font-display text-2xl font-semibold text-ink">{analytics.missed_calls}</p>
            </Card>
            <Card className="p-4 sm:p-5">
              <p className="text-xs text-muted">Avg duration</p>
              <p className="mt-1 font-display text-2xl font-semibold text-ink">
                {analytics.average_call_duration_seconds !== null
                  ? formatCallDuration(Math.round(analytics.average_call_duration_seconds))
                  : "—"}
              </p>
            </Card>
          </section>
        )}

        <div className="mt-7 flex flex-wrap gap-2" role="group" aria-label="Filter calls">
          {FILTERS.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={filter === item.id}
              onClick={() => {
                setFilter(item.id);
                setPage(1);
              }}
              className={`rounded-full px-4 py-2 text-xs font-semibold sm:text-sm ${
                filter === item.id
                  ? "bg-ink text-white"
                  : "border border-rose-200 bg-white text-ink hover:bg-rose-50"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="mt-8">
            <Spinner label="Loading call history…" />
          </div>
        ) : error ? (
          <div className="mt-8 space-y-3">
            <ErrorText>{error}</ErrorText>
            <button
              type="button"
              onClick={() => void load(filter, page)}
              className="text-sm font-semibold text-coral hover:underline"
            >
              Try again
            </button>
          </div>
        ) : history && history.items.length > 0 ? (
          <Card className="mt-6">
            <ul className="divide-y divide-rose-100/70">
              {history.items.map((call) => {
                const isOutgoing = currentUserId ? call.caller_id === currentUserId : false;
                const other = isOutgoing ? call.receiver : call.caller;
                return (
                  <li key={call.id} className="flex items-center justify-between gap-4 py-4">
                    <div className="flex items-center gap-3">
                      <span className="grid h-10 w-10 place-items-center rounded-full bg-[#fbf6f2]">
                        <CallIcon call={call} currentUserId={currentUserId} />
                      </span>
                      <div>
                        <p className="font-semibold text-ink">
                          {other?.display_name ?? "Partner"}
                        </p>
                        <p className="text-xs capitalize text-muted">
                          {isOutgoing ? "Outgoing" : "Incoming"} · {call.status}
                          {call.duration_seconds !== null
                            ? ` · ${formatCallDuration(call.duration_seconds)}`
                            : ""}
                        </p>
                      </div>
                    </div>
                    <time dateTime={call.created_at} suppressHydrationWarning className="text-xs text-muted">
                      {new Date(call.created_at).toLocaleString()}
                    </time>
                  </li>
                );
              })}
            </ul>

            {history.total_pages > 1 && (
              <div className="mt-5 flex items-center justify-between border-t border-rose-100/80 pt-4 text-sm">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="rounded-full border border-rose-200 px-4 py-1.5 font-medium disabled:opacity-45"
                >
                  Previous
                </button>
                <span className="text-xs text-muted">
                  Page {history.page} of {history.total_pages}
                </span>
                <button
                  type="button"
                  disabled={page >= history.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-full border border-rose-200 px-4 py-1.5 font-medium disabled:opacity-45"
                >
                  Next
                </button>
              </div>
            )}
          </Card>
        ) : (
          <Card className="mt-6 text-center">
            <p className="font-display text-2xl font-semibold text-ink">No calls yet.</p>
            <p className="mt-2 text-sm text-muted">
              Start a voice call with your partner anytime from here or the dashboard.
            </p>
          </Card>
        )}
      </main>
    </>
  );
}
