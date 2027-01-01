export type CallStatus =
  | "ringing"
  | "accepted"
  | "declined"
  | "cancelled"
  | "missed"
  | "ended"
  | "failed";

export type CallEndReason =
  | "caller_ended"
  | "receiver_ended"
  | "missed"
  | "declined"
  | "connection_failure"
  | "room_finished"
  | "system_timeout";

export type CallHistoryFilter = "all" | "incoming" | "outgoing" | "missed" | "declined";

export type ParticipantSummary = {
  id: string;
  display_name: string;
  avatar_url?: string | null;
};

export type CallRecord = {
  id: string;
  couple_id: string;
  caller_id: string;
  receiver_id: string;
  room_name: string;
  call_type: "audio";
  status: CallStatus;
  created_at: string;
  accepted_at: string | null;
  ended_at: string | null;
  duration_seconds: number | null;
  end_reason: CallEndReason | null;
  last_state_update: string;
  caller: ParticipantSummary | null;
  receiver: ParticipantSummary | null;
};

export type CallStatusResponse = {
  id: string;
  status: CallStatus;
  accepted_at: string | null;
  ended_at: string | null;
  duration_seconds: number | null;
  end_reason: CallEndReason | null;
  last_state_update: string;
};

export type CallTokenResponse = {
  call_id: string;
  livekit_url: string;
  room_name: string;
  token: string;
  expires_at: string;
};

export type CallHistoryResponse = {
  items: CallRecord[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
};

export type CallAnalyticsSummary = {
  total_calls: number;
  completed_calls: number;
  missed_calls: number;
  declined_calls: number;
  average_call_duration_seconds: number | null;
};

export type MediaConnectionState =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected";
