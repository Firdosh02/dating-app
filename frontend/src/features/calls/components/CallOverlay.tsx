"use client";

import { Maximize2, Mic, MicOff, Minimize2, Phone, PhoneOff, X } from "lucide-react";
import { useCall } from "@/features/calls/CallProvider";

export function formatCallDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function CallOverlay() {
  const {
    currentUserId,
    activeCall,
    mediaState,
    isMuted,
    isExpanded,
    durationSeconds,
    error,
    micError,
    busy,
    partnerReconnecting,
    acceptIncomingCall,
    declineIncomingCall,
    cancelOutgoingCall,
    hangUpCall,
    toggleMute,
    setExpanded,
    clearError,
  } = useCall();

  const isCaller = Boolean(activeCall && currentUserId && activeCall.caller_id === currentUserId);
  const partner = activeCall
    ? isCaller
      ? activeCall.receiver
      : activeCall.caller
    : null;
  const partnerName = partner?.display_name ?? "Your partner";
  const partnerInitial = partnerName.slice(0, 1).toUpperCase();

  const connectionLabel = partnerReconnecting
    ? "Partner reconnecting…"
    : mediaState === "connected"
      ? "Connected"
      : mediaState === "reconnecting"
        ? "Reconnecting…"
        : mediaState === "connecting"
          ? "Connecting…"
          : "Disconnected";

  // Dismissible error toast when no call overlay is open
  const errorToast = error && !activeCall && (
    <div
      role="alert"
      className="fixed bottom-5 right-5 z-50 flex max-w-sm items-start gap-3 rounded-2xl border border-red-200 bg-white px-4 py-3 text-sm text-ink shadow-card"
    >
      <p className="flex-1 text-red-800">{error}</p>
      <button
        type="button"
        onClick={clearError}
        aria-label="Dismiss call error"
        className="rounded-full p-1 text-muted hover:bg-rose-50 hover:text-ink"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );

  if (!activeCall) {
    return errorToast || null;
  }

  // Wait until currentUserId is resolved before deciding caller vs receiver UI
  if (activeCall.status === "ringing" && !currentUserId) {
    return (
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Loading voice call"
        className="fixed inset-0 z-50 grid place-items-center bg-[#30252a]/45 p-5 backdrop-blur-sm"
      >
        <div className="w-full max-w-sm rounded-[2rem] border border-rose-100 bg-[#fffaf7] p-8 text-center shadow-2xl">
          <p className="text-sm font-semibold text-ink">Connecting call state…</p>
        </div>
      </div>
    );
  }

  // Incoming call modal
  if (activeCall.status === "ringing" && !isCaller) {
    return (
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Incoming voice call"
        className="fixed inset-0 z-50 grid place-items-center bg-[#30252a]/45 p-5 backdrop-blur-sm"
      >
        <div className="w-full max-w-sm rounded-[2rem] border border-rose-100 bg-[#fffaf7] p-8 text-center shadow-2xl">
          <div className="mx-auto grid h-20 w-20 animate-pulse place-items-center rounded-full bg-[#f6e7df] font-display text-3xl font-semibold text-ink">
            {partnerInitial}
          </div>
          <p className="mt-5 text-xs font-bold uppercase tracking-[.16em] text-coral">
            Incoming voice call
          </p>
          <h2 className="mt-2 font-display text-3xl font-semibold text-ink">{partnerName}</h2>
          {error && (
            <p role="alert" className="mt-4 rounded-2xl bg-red-50 px-4 py-3 text-xs text-red-800">
              {error}
            </p>
          )}
          <div className="mt-8 flex items-center justify-center gap-4">
            <button
              type="button"
              disabled={busy}
              onClick={() => void declineIncomingCall()}
              aria-label="Decline call"
              className="inline-flex min-h-12 items-center gap-2 rounded-full bg-red-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-red-700 disabled:opacity-50"
            >
              <PhoneOff className="h-4 w-4" /> Decline
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void acceptIncomingCall()}
              aria-label="Accept call"
              className="inline-flex min-h-12 items-center gap-2 rounded-full bg-emerald-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:opacity-50"
            >
              <Phone className="h-4 w-4" /> Accept
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Outgoing call modal
  if (activeCall.status === "ringing" && isCaller) {
    return (
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Outgoing voice call"
        className="fixed inset-0 z-50 grid place-items-center bg-[#30252a]/45 p-5 backdrop-blur-sm"
      >
        <div className="w-full max-w-sm rounded-[2rem] border border-rose-100 bg-[#fffaf7] p-8 text-center shadow-2xl">
          <div className="mx-auto grid h-20 w-20 animate-pulse place-items-center rounded-full bg-[#f6e7df] font-display text-3xl font-semibold text-ink">
            {partnerInitial}
          </div>
          <p className="mt-5 text-xs font-bold uppercase tracking-[.16em] text-coral">Calling…</p>
          <h2 className="mt-2 font-display text-3xl font-semibold text-ink">{partnerName}</h2>
          <p className="mt-2 text-sm text-muted">Waiting for your partner to answer.</p>
          {error && (
            <p role="alert" className="mt-4 rounded-2xl bg-red-50 px-4 py-3 text-xs text-red-800">
              {error}
            </p>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={() => void cancelOutgoingCall()}
            aria-label="Cancel call"
            className="mt-8 inline-flex min-h-12 items-center gap-2 rounded-full bg-red-600 px-7 py-3 text-sm font-semibold text-white transition hover:bg-red-700 disabled:opacity-50"
          >
            <PhoneOff className="h-4 w-4" /> Cancel
          </button>
        </div>
      </div>
    );
  }

  // Active call — expanded view
  if (activeCall.status === "accepted" && isExpanded) {
    return (
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Active voice call"
        className="fixed inset-0 z-50 grid place-items-center bg-[#30252a]/50 p-5 backdrop-blur-sm"
      >
        <div className="w-full max-w-md rounded-[2rem] border border-rose-100 bg-[#fffaf7] p-8 text-center shadow-2xl">
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setExpanded(false)}
              aria-label="Minimize call"
              className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-white px-3 py-1.5 text-xs font-semibold text-ink hover:bg-rose-50"
            >
              <Minimize2 className="h-3.5 w-3.5" /> Minimize
            </button>
          </div>
          <div className="mx-auto mt-2 grid h-24 w-24 place-items-center rounded-full bg-[#e9ebdf] font-display text-4xl font-semibold text-ink">
            {partnerInitial}
          </div>
          <h2 className="mt-5 font-display text-3xl font-semibold text-ink">{partnerName}</h2>
          <p className="mt-2 font-mono text-lg font-semibold text-ink" aria-live="off">
            {formatCallDuration(durationSeconds)}
          </p>
          <p className="mt-1 text-xs font-semibold uppercase tracking-[.14em] text-muted" role="status">
            {connectionLabel}
          </p>

          {(micError || error) && (
            <p role="alert" className="mt-4 rounded-2xl bg-red-50 px-4 py-3 text-xs text-red-800">
              {micError || error}
            </p>
          )}

          <div className="mt-8 flex items-center justify-center gap-4">
            <button
              type="button"
              onClick={() => void toggleMute()}
              aria-label={isMuted ? "Unmute microphone" : "Mute microphone"}
              aria-pressed={isMuted}
              className={`inline-flex min-h-12 items-center gap-2 rounded-full border px-6 py-3 text-sm font-semibold transition ${
                isMuted
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : "border-rose-200 bg-white text-ink hover:bg-rose-50"
              }`}
            >
              {isMuted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              {isMuted ? "Unmute" : "Mute"}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void hangUpCall()}
              aria-label="End call"
              className="inline-flex min-h-12 items-center gap-2 rounded-full bg-red-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-red-700 disabled:opacity-50"
            >
              <PhoneOff className="h-4 w-4" /> End call
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Active call — persistent floating mini-call widget
  if (activeCall.status === "accepted") {
    return (
      <aside
        aria-label="Active call controls"
        className="fixed bottom-4 right-4 z-40 flex items-center gap-3 rounded-full border border-rose-200 bg-white/95 px-4 py-2.5 shadow-xl backdrop-blur"
      >
        <span
          className={`grid h-9 w-9 place-items-center rounded-full bg-[#e9ebdf] font-display text-sm font-semibold text-ink`}
          aria-hidden
        >
          {partnerInitial}
        </span>
        <div className="min-w-0 pr-1">
          <p className="truncate text-xs font-semibold text-ink">{partnerName}</p>
          <p className="flex items-center gap-1.5 text-[11px] text-muted">
            <span
              className={`h-2 w-2 rounded-full ${
                mediaState === "connected" && !partnerReconnecting ? "bg-emerald-500" : "bg-amber-400"
              }`}
              aria-hidden
            />
            <span className="font-mono">{formatCallDuration(durationSeconds)}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={() => void toggleMute()}
          aria-label={isMuted ? "Unmute microphone" : "Mute microphone"}
          className={`grid h-9 w-9 place-items-center rounded-full border transition ${
            isMuted
              ? "border-amber-300 bg-amber-50 text-amber-900"
              : "border-rose-200 bg-[#fffaf7] text-ink hover:bg-rose-50"
          }`}
        >
          {isMuted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
        </button>
        <button
          type="button"
          onClick={() => setExpanded(true)}
          aria-label="Expand call"
          className="grid h-9 w-9 place-items-center rounded-full border border-rose-200 bg-[#fffaf7] text-ink hover:bg-rose-50"
        >
          <Maximize2 className="h-4 w-4" />
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void hangUpCall()}
          aria-label="End call"
          className="grid h-9 w-9 place-items-center rounded-full bg-red-600 text-white hover:bg-red-700 disabled:opacity-50"
        >
          <PhoneOff className="h-4 w-4" />
        </button>
      </aside>
    );
  }

  return errorToast || null;
}
