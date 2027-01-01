"use client";

import { Card } from "@/components/Ui";
import type { EngagementTrendPoint } from "@/types/analytics";

type Props = {
  trends: EngagementTrendPoint[];
};

function shortDate(iso: string): string {
  const parts = iso.split("-");
  if (parts.length !== 3) return iso;
  return `${parts[1]}/${parts[2]}`;
}

export function EngagementChart({ trends }: Props) {
  if (!trends.length) {
    return (
      <Card>
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[.14em] text-coral">
              Engagement trends
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-ink">
              Activity over time
            </h2>
          </div>
        </div>
        <div className="mt-6 rounded-2xl border border-dashed border-rose-200 px-6 py-10 text-center text-sm text-muted">
          No session trends yet for this period. Play a game together to see your activity grow.
        </div>
      </Card>
    );
  }

  const maxGames = Math.max(
    1,
    ...trends.map((point) => Math.max(point.games_started, point.games_completed + point.games_abandoned))
  );
  const maxQuestions = Math.max(1, ...trends.map((point) => point.questions_answered));
  const width = 640;
  const height = 200;
  const padX = 28;
  const padY = 20;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;
  const stepX = trends.length > 1 ? plotW / (trends.length - 1) : 0;

  const questionPoints = trends
    .map((point, idx) => {
      const x = trends.length === 1 ? padX + plotW / 2 : padX + idx * stepX;
      const y = padY + plotH - (point.questions_answered / maxQuestions) * plotH;
      return `${x},${y}`;
    })
    .join(" ");

  const barWidth = Math.max(8, Math.min(28, plotW / Math.max(trends.length * 1.8, 1)));

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.14em] text-coral">
            Engagement trends
          </p>
          <h2 className="mt-2 font-display text-2xl font-semibold text-ink">
            Activity over time
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-xs text-muted">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#707957]" /> Completed
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#e6c4b8]" /> Ended early
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-coral" /> Questions answered
          </span>
        </div>
      </div>

      <div className="mt-6 w-full overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height + 28}`}
          className="h-auto w-full min-w-[320px]"
          role="img"
          aria-label="Engagement trend chart showing completed games, abandoned sessions, and questions answered over time"
        >
          {[0, 0.5, 1].map((ratio) => {
            const y = padY + plotH * (1 - ratio);
            return (
              <line
                key={ratio}
                x1={padX}
                x2={width - padX}
                y1={y}
                y2={y}
                stroke="#f2e4de"
                strokeWidth="1"
              />
            );
          })}

          {trends.map((point, idx) => {
            const centerX = trends.length === 1 ? padX + plotW / 2 : padX + idx * stepX;
            const completedH = (point.games_completed / maxGames) * plotH;
            const abandonedH = (point.games_abandoned / maxGames) * plotH;
            const completedY = padY + plotH - completedH;
            const abandonedY = completedY - abandonedH;
            const showLabel =
              trends.length <= 10 || idx === 0 || idx === trends.length - 1 || idx % Math.ceil(trends.length / 6) === 0;

            return (
              <g key={point.date}>
                {completedH > 0 && (
                  <rect
                    x={centerX - barWidth / 2}
                    y={completedY}
                    width={barWidth}
                    height={completedH}
                    rx="4"
                    fill="#707957"
                    opacity="0.85"
                  >
                    <title>{`${point.date}: ${point.games_completed} completed`}</title>
                  </rect>
                )}
                {abandonedH > 0 && (
                  <rect
                    x={centerX - barWidth / 2}
                    y={abandonedY}
                    width={barWidth}
                    height={abandonedH}
                    rx="4"
                    fill="#e6c4b8"
                  >
                    <title>{`${point.date}: ${point.games_abandoned} ended early`}</title>
                  </rect>
                )}
                {showLabel && (
                  <text
                    x={centerX}
                    y={height + 16}
                    textAnchor="middle"
                    fontSize="10"
                    fill="#81736f"
                  >
                    {shortDate(point.date)}
                  </text>
                )}
              </g>
            );
          })}

          {trends.length > 1 && (
            <polyline
              fill="none"
              stroke="#e76f61"
              strokeWidth="2.5"
              strokeLinejoin="round"
              strokeLinecap="round"
              points={questionPoints}
            />
          )}

          {trends.map((point, idx) => {
            const x = trends.length === 1 ? padX + plotW / 2 : padX + idx * stepX;
            const y = padY + plotH - (point.questions_answered / maxQuestions) * plotH;
            return (
              <circle key={`q-${point.date}`} cx={x} cy={y} r="4" fill="#e76f61">
                <title>{`${point.date}: ${point.questions_answered} questions answered`}</title>
              </circle>
            );
          })}
        </svg>
      </div>
    </Card>
  );
}
