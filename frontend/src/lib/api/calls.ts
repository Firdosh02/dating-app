import { api } from "@/lib/api/client";
import type {
  CallAnalyticsSummary,
  CallHistoryFilter,
  CallHistoryResponse,
  CallRecord,
  CallStatusResponse,
  CallTokenResponse,
} from "@/types/calls";

export const createCall = (metadata: Record<string, unknown> = {}) =>
  api<CallRecord>("/calls", {
    method: "POST",
    body: JSON.stringify({ call_type: "audio", metadata }),
  });

export const getActiveCall = () => api<CallRecord | null>("/calls/active");

export const getCallDetail = (callId: string) =>
  api<CallRecord>(`/calls/${encodeURIComponent(callId)}`);

export const getCallStatus = (callId: string) =>
  api<CallStatusResponse>(`/calls/${encodeURIComponent(callId)}/status`);

export const acceptCall = (callId: string) =>
  api<CallRecord>(`/calls/${encodeURIComponent(callId)}/accept`, { method: "POST" });

export const declineCall = (callId: string) =>
  api<CallRecord>(`/calls/${encodeURIComponent(callId)}/decline`, { method: "POST" });

export const cancelCall = (callId: string) =>
  api<CallRecord>(`/calls/${encodeURIComponent(callId)}/cancel`, { method: "POST" });

export const endCall = (callId: string) =>
  api<CallRecord>(`/calls/${encodeURIComponent(callId)}/end`, { method: "POST" });

export const getCallToken = (callId: string) =>
  api<CallTokenResponse>(`/calls/${encodeURIComponent(callId)}/token`, { method: "POST" });

export function getCallHistory(params: {
  filter?: CallHistoryFilter;
  start_date?: string;
  end_date?: string;
  page?: number;
  page_size?: number;
} = {}) {
  const qs = new URLSearchParams();
  if (params.filter) qs.set("filter", params.filter);
  if (params.start_date) qs.set("start_date", params.start_date);
  if (params.end_date) qs.set("end_date", params.end_date);
  if (params.page !== undefined) qs.set("page", String(params.page));
  if (params.page_size !== undefined) qs.set("page_size", String(params.page_size));
  const suffix = qs.toString();
  return api<CallHistoryResponse>(`/calls/history${suffix ? `?${suffix}` : ""}`);
}

export const getCallAnalytics = () => api<CallAnalyticsSummary>("/calls/analytics");
