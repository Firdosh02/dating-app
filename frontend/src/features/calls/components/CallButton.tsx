"use client";

import { Phone } from "lucide-react";
import { useCall } from "@/features/calls/CallProvider";

export function CallButton({
  className = "",
  label = "Call partner",
}: {
  className?: string;
  label?: string;
}) {
  const { activeCall, busy, startOutgoingCall, setExpanded } = useCall();

  if (activeCall) {
    return (
      <button
        type="button"
        onClick={() => setExpanded(true)}
        className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm font-semibold text-emerald-900 transition hover:bg-emerald-100 ${className}`}
      >
        <Phone className="h-4 w-4" /> Return to call
      </button>
    );
  }

  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => void startOutgoingCall()}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-full bg-coral px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-[#df5d51] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-coral disabled:opacity-55 ${className}`}
    >
      <Phone className="h-4 w-4" />
      {busy ? "Calling…" : label}
    </button>
  );
}
