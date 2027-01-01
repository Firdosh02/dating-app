"use client";

import { Maximize2, Mic, MicOff, Phone } from "lucide-react";
import { useCall } from "@/features/calls/CallProvider";
import { formatCallDuration } from "./CallOverlay";

export function GameCallBar() {
  const { activeCall, mediaState, isMuted, durationSeconds, toggleMute, setExpanded } = useCall();
  if (!activeCall || activeCall.status !== "accepted") return null;

  return (
    <div
      role="status"
      aria-label="Voice call active during game"
      className="flex items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/80 px-4 py-2.5 text-xs text-emerald-950"
    >
      <span className="inline-flex items-center gap-2 font-semibold">
        <Phone className="h-3.5 w-3.5 text-emerald-700" />
        Voice call · <span className="font-mono">{formatCallDuration(durationSeconds)}</span>
        <span className="text-emerald-800/80">
          ({mediaState === "connected" ? "Connected" : mediaState})
        </span>
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => void toggleMute()}
          aria-label={isMuted ? "Unmute microphone" : "Mute microphone"}
          className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-white px-2.5 py-1 font-semibold hover:bg-emerald-100"
        >
          {isMuted ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
          {isMuted ? "Muted" : "Mute"}
        </button>
        <button
          type="button"
          onClick={() => setExpanded(true)}
          aria-label="Open call screen"
          className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-white px-2.5 py-1 font-semibold hover:bg-emerald-100"
        >
          <Maximize2 className="h-3.5 w-3.5" /> Call
        </button>
      </div>
    </div>
  );
}
