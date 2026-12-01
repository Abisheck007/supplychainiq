import { apiRequest } from "./api";

// Mirrors backend/app/observability/schemas.py. All durations are in ms.
export type Period = "15m" | "1h" | "6h" | "24h" | "7d";
export type DataStatus = "available" | "no_data" | "partial" | "unavailable";
export type MetricGroup = "workflows" | "agents" | "tools" | "llm" | "guardrails" | "evaluations" | "cost";
export interface TimeWindow { start: string; end: string; period: Period }
export interface MetricValue { value: number | null; status: DataStatus }
export interface Overview { window: TimeWindow; status: DataStatus; metrics: Record<string, MetricValue> }
export interface MetricRow { labels: Record<string, string>; value: number }
export interface Breakdown { window: TimeWindow; status: DataStatus; series: Record<string, MetricRow[]>; series_status: Record<string, DataStatus> }
export interface Point { timestamp: string; value: number | null }
export interface Trends { window: TimeWindow; step_seconds: number; status: DataStatus; series: Record<string, Point[]>; series_status: Record<string, DataStatus> }
export interface SpanView { span_id: string; parent_span_id: string | null; operation: string; service: string; start_time: string; duration_ms: number; status: "error" | "ok" | "unset" }
export interface TraceSummary { trace_id: string; operation: string; service: string; start_time: string; duration_ms: number; span_count: number; has_error: boolean }
export interface TraceDetail extends TraceSummary { spans: SpanView[] }
export interface TraceList { window: TimeWindow; traces: TraceSummary[]; limit: number; limit_reached: boolean }
export interface Health { checked_at: string; status: "reachable" | "degraded" | "unavailable"; components: Record<string, { status: "reachable" | "unavailable" }> }

function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  // Existing shared client supplies base URL, JWT and HTTP error handling.
  return apiRequest<T>(`observability/${path}`, { method: "GET", signal });
}
function windowQuery(period: Period): string {
  return new URLSearchParams({ period }).toString();
}
export function getObservabilityOverview(period: Period, signal?: AbortSignal) {
  return get<Overview>(`overview?${windowQuery(period)}`, signal);
}
export function getObservabilityTrends(period: Period, signal?: AbortSignal) {
  return get<Trends>(`trends?${windowQuery(period)}`, signal);
}
export function getObservabilityMetrics(group: MetricGroup, period: Period, signal?: AbortSignal) {
  return get<Breakdown>(`metrics/${encodeURIComponent(group)}?${windowQuery(period)}`, signal);
}
export function getObservabilityTraces(period: Period, limit = 25, operation = "", signal?: AbortSignal) {
  const query = new URLSearchParams({ period, limit: String(Math.max(1, Math.min(100, Math.trunc(limit)))) });
  if (operation.trim()) query.set("operation", operation.trim());
  return get<TraceList>(`traces?${query.toString()}`, signal);
}
export function getObservabilityTrace(traceId: string, signal?: AbortSignal) {
  return get<TraceDetail>(`traces/${encodeURIComponent(traceId)}`, signal);
}
export function getObservabilityHealth(signal?: AbortSignal) {
  return get<Health>("health", signal);
}
