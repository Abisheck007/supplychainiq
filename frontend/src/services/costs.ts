
import { apiRequest } from "./api";

export type CostType =
  | "llm"
  | "tool"
  | "embedding"
  | "infrastructure"
  | "workflow";

export type CostGroupBy = "cost_type" | "model" | "workflow";

export interface CostFilters {
  days?: number;
  cost_type?: CostType;
  model_name?: string;
  workflow_id?: string;
}

export interface CostPeriod {
  days: number;
  start: string;
  end_exclusive: string;
}

export interface CostSummaryResponse {
  success: boolean;
  currency: string;
  period: CostPeriod;
  total_spend_usd: number;
  average_direct_event_usd: number;
  direct_event_count: number;
  record_count: number;
  rollup_count: number;
  workflow_rollup_usd: number;
  excluded_amount_count: number;
  note: string;
}

export interface CostHistoryRecord {
  record_id: string;
  created_at: string;
  cost_type: string;
  user_id?: string | null;
  trace_id?: string | null;
  workflow_id?: string | null;
  model_name?: string | null;
  amount_usd: number | null;
  currency: string;
  is_rollup: boolean;
  valid_amount: boolean;
  legacy_derived: boolean;
}

export interface CostHistoryResponse {
  success: boolean;
  currency: string;
  period: CostPeriod;
  items: CostHistoryRecord[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
}

export interface CostTrendPoint {
  date: string;
  total_spend_usd: number;
  direct_event_count: number;
  workflow_rollup_usd: number;
}

export interface CostTrendsResponse {
  success: boolean;
  currency: string;
  period: CostPeriod;
  granularity: "day";
  points: CostTrendPoint[];
}

export interface CostBreakdownItem {
  name: string;
  total_spend_usd: number;
  workflow_rollup_usd: number;
  direct_event_count: number;
  record_count: number;
}

export interface CostBreakdownResponse {
  success: boolean;
  currency: string;
  period: CostPeriod;
  group_by: CostGroupBy;
  limit: number;
  items: CostBreakdownItem[];
}

function buildQuery(
  filters: CostFilters,
  extra: Record<string, string | number> = {}
): string {
  const query = new URLSearchParams();

  if (filters.days !== undefined) {
    query.set("days", String(filters.days));
  }

  if (filters.cost_type) {
    query.set("cost_type", filters.cost_type);
  }

  if (filters.model_name?.trim()) {
    query.set("model_name", filters.model_name.trim());
  }

  if (filters.workflow_id?.trim()) {
    query.set("workflow_id", filters.workflow_id.trim());
  }

  Object.entries(extra).forEach(([key, value]) => {
    query.set(key, String(value));
  });

  return query.toString();
}

export function getCostSummary(
  filters: CostFilters,
  signal?: AbortSignal
) {
  return apiRequest<CostSummaryResponse>(
    `costs/summary?${buildQuery(filters)}`,
    { signal }
  );
}

export function getCostHistory(
  filters: CostFilters,
  page = 1,
  pageSize = 10,
  signal?: AbortSignal
) {
  return apiRequest<CostHistoryResponse>(
    `costs/history?${buildQuery(filters, {
      page,
      page_size: pageSize,
    })}`,
    { signal }
  );
}

export function getCostTrends(
  filters: CostFilters,
  signal?: AbortSignal
) {
  return apiRequest<CostTrendsResponse>(
    `costs/trends?${buildQuery(filters)}`,
    { signal }
  );
}

export function getCostBreakdown(
  filters: CostFilters,
  groupBy: CostGroupBy = "cost_type",
  signal?: AbortSignal
) {
  return apiRequest<CostBreakdownResponse>(
    `costs/breakdown?${buildQuery(filters, {
      group_by: groupBy,
      limit: 100,
    })}`,
    { signal }
  );
}
