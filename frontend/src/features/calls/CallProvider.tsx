"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ConnectionState, Room, RoomEvent, Track, type RemoteTrack } from "livekit-client";
import {
  acceptCall as apiAcceptCall,
  cancelCall as apiCancelCall,
  createCall as apiCreateCall,
  declineCall as apiDeclineCall,
  endCall as apiEndCall,
  getActiveCall,
  getCallToken,
} from "@/lib/api/calls";
import { getToken } from "@/lib/api/client";
import { getMe } from "@/lib/api/users";
import type { CallRecord, MediaConnectionState } from "@/types/calls";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1";

function callsWsUrl(): string {
  const base =
    typeof window !== "undefined" &&
    window.location.hostname !== "localhost" &&
    window.location.hostname !== "127.0.0.1"
      ? `${window.location.origin}/api/v1`
      : API_URL;
  const parsed = new URL(base);
  parsed.protocol = parsed.protocol === "https:" ? "wss:" : "ws:";
  parsed.pathname = `${parsed.pathname.replace(/\/$/, "")}/ws/calls`;
  return parsed.toString();
}

export type CallContextValue = {
  currentUserId: string | null;
  activeCall: CallRecord | null;
  mediaState: MediaConnectionState;
  isMuted: boolean;
  isExpanded: boolean;
  durationSeconds: number;
  error: string;
  micError: string;
  busy: boolean;
  partnerReconnecting: boolean;
  startOutgoingCall: () => Promise<void>;
  acceptIncomingCall: () => Promise<void>;
  declineIncomingCall: () => Promise<void>;
  cancelOutgoingCall: () => Promise<void>;
  hangUpCall: () => Promise<void>;
  toggleMute: () => Promise<void>;
  setExpanded: (expanded: boolean) => void;
  clearError: () => void;
  cleanupOnLogout: () => void;
  syncActiveCall: () => Promise<void>;
};

const CallContext = createContext<CallContextValue | null>(null);

export function useCall(): CallContextValue {
  const ctx = useContext(CallContext);
  if (!ctx) throw new Error("useCall must be used inside CallProvider");
  return ctx;
}

export function CallProvider({ children }: { children: ReactNode }) {
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [activeCall, setActiveCall] = useState<CallRecord | null>(null);
  const [mediaState, setMediaState] = useState<MediaConnectionState>("idle");
  const [isMuted, setIsMuted] = useState(false);
  const [isExpanded, setExpanded] = useState(false);
  const [durationSeconds, setDurationSeconds] = useState(0);
  const [error, setError] = useState("");
  const [micError, setMicError] = useState("");
  const [busy, setBusy] = useState(false);
  const [partnerReconnecting, setPartnerReconnecting] = useState(false);

  const roomRef = useRef<Room | null>(null);
  const connectedCallIdRef = useRef<string | null>(null);
  const audioContainerRef = useRef<HTMLDivElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);

  const disconnectRoom = useCallback(() => {
    const room = roomRef.current;
    roomRef.current = null;
    connectedCallIdRef.current = null;
    if (room) {
      room.removeAllListeners();
      void room.disconnect(true).catch(() => undefined);
    }
    if (audioContainerRef.current) {
      audioContainerRef.current.innerHTML = "";
    }
    setMediaState("idle");
    setIsMuted(false);
    setPartnerReconnecting(false);
  }, []);

  const connectToLiveKit = useCallback(
    async (callId: string) => {
      if (connectedCallIdRef.current === callId && roomRef.current) return;
      disconnectRoom();
      connectedCallIdRef.current = callId;
      setMediaState("connecting");
      setMicError("");
      setError("");

      try {
        const tokenResp = await getCallToken(callId);
        const room = new Room({
          adaptiveStream: false,
          dynacast: false,
        });
        roomRef.current = room;

        room.on(RoomEvent.ConnectionStateChanged, (state) => {
          if (state === ConnectionState.Connected) setMediaState("connected");
          else if (state === ConnectionState.Reconnecting) setMediaState("reconnecting");
          else if (state === ConnectionState.Connecting) setMediaState("connecting");
          else if (state === ConnectionState.Disconnected) setMediaState("disconnected");
        });

        room.on(RoomEvent.TrackSubscribed, (track: RemoteTrack) => {
          if (track.kind !== Track.Kind.Audio || !audioContainerRef.current) return;
          const el = track.attach();
          el.autoplay = true;
          audioContainerRef.current.appendChild(el);
        });

        room.on(RoomEvent.TrackUnsubscribed, (track: RemoteTrack) => {
          track.detach().forEach((el) => el.remove());
        });

        room.on(RoomEvent.ParticipantDisconnected, () => {
          setPartnerReconnecting(true);
        });

        room.on(RoomEvent.ParticipantConnected, () => {
          setPartnerReconnecting(false);
        });

        await room.connect(tokenResp.livekit_url, tokenResp.token);
        setMediaState("connected");

        try {
          await room.localParticipant.setMicrophoneEnabled(true);
          setIsMuted(false);
        } catch {
          setIsMuted(true);
          setMicError(
            "Microphone access was blocked. Allow microphone permission in your browser settings to talk."
          );
        }
      } catch (cause) {
        connectedCallIdRef.current = null;
        setMediaState("disconnected");
        setError(
          cause instanceof Error
            ? cause.message
            : "Could not connect to voice audio. Please check LiveKit configuration."
        );
      }
    },
    [disconnectRoom]
  );

  const ensureCurrentUser = useCallback(async (): Promise<string | null> => {
    if (currentUserId) return currentUserId;
    if (!getToken()) return null;
    try {
      const me = await getMe();
      setCurrentUserId(me.id);
      return me.id;
    } catch {
      return null;
    }
  }, [currentUserId]);

  const syncActiveCall = useCallback(async () => {
    if (!getToken()) return;
    await ensureCurrentUser();
    try {
      const current = await getActiveCall();
      setActiveCall(current);
      if (!current) {
        disconnectRoom();
        setExpanded(false);
        return;
      }
      setError("");
      if (current.status === "accepted" && connectedCallIdRef.current !== current.id) {
        await connectToLiveKit(current.id);
      } else if (current.status !== "ringing" && current.status !== "accepted") {
        disconnectRoom();
      }
    } catch {
      // Keep UI responsive; transient failures will recover on next WS event/action.
    }
  }, [connectToLiveKit, disconnectRoom, ensureCurrentUser]);

  // Load current user & recover active call on mount when authenticated
  useEffect(() => {
    const token = getToken();
    if (!token) return;
    let active = true;
    getMe()
      .then((me) => {
        if (!active) return;
        setCurrentUserId(me.id);
        void syncActiveCall();
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [syncActiveCall]);

  // Authenticated call signaling WebSocket
  useEffect(() => {
    const token = getToken();
    if (!token) return;
    let closedByUser = false;

    const connectWs = () => {
      if (closedByUser) return;
      const latestToken = getToken();
      if (!latestToken) return;
      const ws = new WebSocket(callsWsUrl(), ["togetherai.v1", `bearer.${latestToken}`]);
      wsRef.current = ws;

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(String(event.data)) as { event?: string; payload?: Record<string, unknown> };
          switch (msg.event) {
            case "incoming_call":
            case "outgoing_call_started":
            case "call_accepted":
            case "call_state_updated":
              void syncActiveCall();
              break;
            case "call_declined":
              setActiveCall(null);
              disconnectRoom();
              setExpanded(false);
              setError("Your partner declined the call.");
              break;
            case "call_cancelled":
              setActiveCall(null);
              disconnectRoom();
              setExpanded(false);
              break;
            case "call_missed":
              setActiveCall(null);
              disconnectRoom();
              setExpanded(false);
              setError("No answer — the call was missed.");
              break;
            case "call_ended":
              setActiveCall(null);
              disconnectRoom();
              setExpanded(false);
              break;
            case "partner_busy":
              setError("Your partner is currently busy in another call.");
              break;
            case "call_reconnecting":
              setPartnerReconnecting(true);
              break;
            case "call_reconnected":
              setPartnerReconnecting(false);
              break;
            default:
              break;
          }
        } catch {
          // Ignore malformed frame
        }
      };

      ws.onclose = () => {
        wsRef.current = null;
        if (!closedByUser && getToken()) {
          reconnectTimerRef.current = window.setTimeout(connectWs, 3000);
        }
      };
    };

    connectWs();
    return () => {
      closedByUser = true;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [currentUserId, disconnectRoom, syncActiveCall]);

  // Keep call state synchronized even if a WebSocket frame was missed or user logged in
  // after CallProvider initially mounted in the root layout.
  useEffect(() => {
    const id = window.setInterval(() => {
      if (!getToken()) return;
      if (!currentUserId || !activeCall) {
        void syncActiveCall();
      }
    }, 3000);
    return () => window.clearInterval(id);
  }, [activeCall, currentUserId, syncActiveCall]);

  // Call duration timer driven by authoritative accepted_at
  useEffect(() => {
    if (!activeCall || activeCall.status !== "accepted" || !activeCall.accepted_at) {
      setDurationSeconds(0);
      return;
    }
    const startMs = Date.parse(activeCall.accepted_at);
    const tick = () => setDurationSeconds(Math.max(0, Math.floor((Date.now() - startMs) / 1000)));
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [activeCall]);

  const startOutgoingCall = useCallback(async () => {
    if (busy || activeCall) return;
    setBusy(true);
    setError("");
    setMicError("");
    try {
      const created = await apiCreateCall();
      setCurrentUserId(created.caller_id);
      setActiveCall(created);
      setExpanded(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not start the call.");
      // If a call is already ringing/active for this couple (e.g. partner called first),
      // immediately sync so the incoming call modal appears right away.
      await syncActiveCall();
    } finally {
      setBusy(false);
    }
  }, [activeCall, busy, syncActiveCall]);

  const acceptIncomingCall = useCallback(async () => {
    if (!activeCall || busy) return;
    setBusy(true);
    setError("");
    try {
      const accepted = await apiAcceptCall(activeCall.id);
      setActiveCall(accepted);
      setExpanded(true);
      await connectToLiveKit(accepted.id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not accept the call.");
      await syncActiveCall();
    } finally {
      setBusy(false);
    }
  }, [activeCall, busy, connectToLiveKit, syncActiveCall]);

  const declineIncomingCall = useCallback(async () => {
    if (!activeCall || busy) return;
    setBusy(true);
    setError("");
    try {
      await apiDeclineCall(activeCall.id);
      setActiveCall(null);
      disconnectRoom();
      setExpanded(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not decline the call.");
      await syncActiveCall();
    } finally {
      setBusy(false);
    }
  }, [activeCall, busy, disconnectRoom, syncActiveCall]);

  const cancelOutgoingCall = useCallback(async () => {
    if (!activeCall || busy) return;
    setBusy(true);
    setError("");
    try {
      await apiCancelCall(activeCall.id);
      setActiveCall(null);
      disconnectRoom();
      setExpanded(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not cancel the call.");
      await syncActiveCall();
    } finally {
      setBusy(false);
    }
  }, [activeCall, busy, disconnectRoom, syncActiveCall]);

  const hangUpCall = useCallback(async () => {
    if (!activeCall || busy) return;
    setBusy(true);
    setError("");
    try {
      await apiEndCall(activeCall.id);
    } catch {
      // Still clean up local media tracks
    } finally {
      setActiveCall(null);
      disconnectRoom();
      setExpanded(false);
      setBusy(false);
    }
  }, [activeCall, busy, disconnectRoom]);

  const toggleMute = useCallback(async () => {
    const room = roomRef.current;
    if (!room) return;
    const nextMuted = !isMuted;
    try {
      await room.localParticipant.setMicrophoneEnabled(!nextMuted);
      setIsMuted(nextMuted);
      setMicError("");
    } catch {
      setMicError(
        "Microphone access was blocked. Allow microphone permission in your browser settings."
      );
    }
  }, [isMuted]);

  const cleanupOnLogout = useCallback(() => {
    disconnectRoom();
    wsRef.current?.close();
    wsRef.current = null;
    setActiveCall(null);
    setCurrentUserId(null);
    setExpanded(false);
    setError("");
    setMicError("");
  }, [disconnectRoom]);

  const value = useMemo<CallContextValue>(
    () => ({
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
      startOutgoingCall,
      acceptIncomingCall,
      declineIncomingCall,
      cancelOutgoingCall,
      hangUpCall,
      toggleMute,
      setExpanded,
      clearError: () => setError(""),
      cleanupOnLogout,
      syncActiveCall,
    }),
    [
      activeCall,
      acceptIncomingCall,
      busy,
      cancelOutgoingCall,
      cleanupOnLogout,
      currentUserId,
      declineIncomingCall,
      durationSeconds,
      error,
      hangUpCall,
      isExpanded,
      isMuted,
      mediaState,
      micError,
      partnerReconnecting,
      startOutgoingCall,
      syncActiveCall,
      toggleMute,
    ]
  );

  return (
    <CallContext.Provider value={value}>
      {children}
      {/* Hidden container for attached LiveKit remote audio tracks so audio persists across routes */}
      <div ref={audioContainerRef} hidden aria-hidden="true" />
    </CallContext.Provider>
  );
}
