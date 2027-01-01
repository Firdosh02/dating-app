import type { SessionParticipant } from "@/types/api";
import type { SocketStatus } from "@/lib/websocket/client";

export function PartnerStatus({
  partner,
  connected,
  socketStatus,
}: {
  partner: SessionParticipant | null;
  connected: boolean | null;
  socketStatus: SocketStatus;
}) {
  const connectionText = socketStatus === "connected"
    ? connected ? "Connected with you" : "Waiting for them to connect"
    : socketStatus === "reconnecting" || socketStatus === "connecting"
      ? "Restoring the live connection"
      : "Live connection paused";
  return <div className="flex items-center gap-3 rounded-2xl border border-rose-100 bg-white/80 px-4 py-3">
    <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full font-display font-semibold text-ink ${connected ? "bg-[#dce7d5]" : "bg-[#f3e4dd]"}`} aria-hidden>
      {partner?.display_name.slice(0, 1).toUpperCase() ?? "♥"}
    </span>
    <div className="min-w-0">
      <p className="truncate text-sm font-semibold text-ink">{partner?.display_name ?? "Your person"}</p>
      <p className="text-xs text-muted">{connectionText}</p>
    </div>
    <span className={`ml-auto h-2.5 w-2.5 shrink-0 rounded-full ${connected && socketStatus === "connected" ? "bg-emerald-500" : "bg-amber-400"}`} aria-label={connectionText} />
  </div>;
}
