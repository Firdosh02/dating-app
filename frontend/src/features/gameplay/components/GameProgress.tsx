export function GameProgress({ current, total }: { current: number; total: number }) {
  const completed = Math.max(0, Math.min(total, current - 1));
  const percent = total ? (completed / total) * 100 : 0;
  return <div aria-label={`Question ${current} of ${total}`}>
    <div className="mb-2 flex items-center justify-between text-xs font-semibold text-muted">
      <span>Question {Math.min(current, total)} of {total}</span><span>{Math.round(percent)}%</span>
    </div>
    <div className="h-2 overflow-hidden rounded-full bg-[#f0e6e0]">
      <div className="h-full rounded-full bg-coral transition-[width] duration-500" style={{ width: `${percent}%` }} />
    </div>
  </div>;
}
