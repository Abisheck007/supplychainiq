import { apiRequest } from "./api";

export const EVALUATION_TYPES = ["answer", "rag", "agent", "workflow", "business"] as const;
export type EvaluationType = (typeof EVALUATION_TYPES)[number];
export type Gate = "passed" | "failed" | "unknown";
export interface EvaluationFilters {
  days: number;
  evaluation_type: "" | EvaluationType;
  gate: "" | Gate;
  page: number;
  page_size: number;
}
export interface EvaluationStats {
  count: number;
  scored: number;
  average_score: number | null;
  passed: number;
  failed: number;
  unknown: number;
  pass_rate: number | null;
}
export interface EvaluationHistoryItem {
  evaluation_id: string;
  created_at: string;
  evaluation_type: string;
  score: number | null;
  gate: Gate;
  agent: string | null;
  evidence_source: "client_submitted" | "legacy_unverified";
}
export interface EvaluationWorkspace {
  success: boolean;
  period: { days: number; start: string; end_exclusive: string };
  summary: EvaluationStats;
  trends: Array<EvaluationStats & { date: string }>;
  by_type: Array<EvaluationStats & { name: string }>;
  by_agent: Array<EvaluationStats & { name: string }>;
  history: EvaluationHistoryItem[];
  pagination: { page: number; page_size: number; total: number; total_pages: number; max_page: number };
}
export interface EvaluationResult {
  success: boolean;
  evaluation_type: string;
  score: number;
  passed: boolean;
  metrics: Record<string, unknown>;
  quality_gate: { passed: boolean; score: number; threshold: number; decision: string };
  details: Record<string, unknown>;
}
export interface EvaluationDocument {
  _id: string;
  evaluation_type: string;
  created_at: string;
  evidence_source?: string;
  trace_id?: string | null;
  execution_trace_id?: string | null;
  input?: Record<string, unknown>;
  result?: Partial<EvaluationResult>;
}
export interface FeedbackSummary {
  success: boolean;
  count: number;
  rated: number;
  average_rating: number | null;
}
export interface EvaluationRunRequest {
  evaluation_type: EvaluationType;
  data: Record<string, unknown>;
}

export function getEvaluationWorkspace(filters: EvaluationFilters, signal?: AbortSignal) {
  const query = new URLSearchParams({
    days: String(filters.days), page: String(filters.page), page_size: String(filters.page_size),
  });
  if (filters.evaluation_type) query.set("evaluation_type", filters.evaluation_type);
  if (filters.gate) query.set("gate", filters.gate);
  return apiRequest<EvaluationWorkspace>(`evaluations/workspace?${query}`, { signal });
}
export function getEvaluation(id: string, signal?: AbortSignal) {
  return apiRequest<{ success: boolean; evaluation: EvaluationDocument }>(
    `evaluations/${encodeURIComponent(id)}`, { signal },
  );
}
export function getEvaluationFeedback(id: string, signal?: AbortSignal) {
  return apiRequest<FeedbackSummary>(`evaluations/${encodeURIComponent(id)}/feedback`, { signal });
}
export function runEvaluation(payload: EvaluationRunRequest) {
  return apiRequest<EvaluationResult & { evaluation_id: string }>("evaluations/run", {
    method: "POST", body: JSON.stringify(payload),
  });
}
export function submitEvaluationFeedback(id: string, rating: number, comment: string) {
  return apiRequest<{ success: boolean; feedback_id: string }>("evaluations/feedback", {
    method: "POST", body: JSON.stringify({ evaluation_id: id, rating, comment: comment.trim() || null }),
  });
}
