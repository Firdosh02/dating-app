import { api } from "@/lib/api/client";
import type {
  ActivityTimelineResponse,
  AnalyticsOverviewResponse,
  AnalyticsQueryParams,
  CoupleAnalyticsResponse,
  GameAnalyticsResponse,
} from "@/types/analytics";

function buildQuery(params: AnalyticsQueryParams = {}): string {
  const search = new URLSearchParams();
  if (params.period) search.set("period", params.period);
  if (params.start_date) search.set("start_date", params.start_date);
  if (params.end_date) search.set("end_date", params.end_date);
  if (params.page !== undefined) search.set("page", String(params.page));
  if (params.page_size !== undefined) search.set("page_size", String(params.page_size));
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export function getAnalyticsOverview(
  params: Pick<AnalyticsQueryParams, "period" | "start_date" | "end_date"> = {}
): Promise<AnalyticsOverviewResponse> {
  return api<AnalyticsOverviewResponse>(`/analytics/overview${buildQuery(params)}`);
}

export function getCoupleAnalytics(
  params: Pick<AnalyticsQueryParams, "period" | "start_date" | "end_date"> = {}
): Promise<CoupleAnalyticsResponse> {
  return api<CoupleAnalyticsResponse>(`/analytics/couple${buildQuery(params)}`);
}

export function getGameAnalytics(
  params: Pick<AnalyticsQueryParams, "period" | "start_date" | "end_date"> = {}
): Promise<GameAnalyticsResponse> {
  return api<GameAnalyticsResponse>(`/analytics/games${buildQuery(params)}`);
}

export function getActivityTimeline(
  params: AnalyticsQueryParams = {}
): Promise<ActivityTimelineResponse> {
  return api<ActivityTimelineResponse>(`/analytics/activity${buildQuery(params)}`);
}
