
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ??
  "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

type ApiOptions = RequestInit & {
  idempotencyKey?: string;
};

export async function apiRequest<T>(
  path: string,
  options: ApiOptions = {}
): Promise<T> {
  const { idempotencyKey, headers: customHeaders, ...request } = options;

  const headers = new Headers(customHeaders);
  headers.set("Accept", "application/json");

  if (request.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const normalizedPath = path.replace(/^\/+/, "");
  const isLoginRequest =
    normalizedPath.toLowerCase() === "auth/login";

  // Login itself must not use an old access token.
  const token = isLoginRequest
    ? null
    : localStorage.getItem("access_token");

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  } else {
    headers.delete("Authorization");
  }

  if (idempotencyKey) {
    headers.set("Idempotency-Key", idempotencyKey);
  }

  const response = await fetch(
    `${API_BASE_URL}/${normalizedPath}`,
    {
      ...request,
      headers,
    }
  );

  const text = await response.text();
  let data: unknown = null;

  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!response.ok) {
    const detail =
      typeof data === "object" &&
      data !== null &&
      "detail" in data
        ? String(data.detail)
        : `Request failed (${response.status})`;

    // A failed login means invalid credentials or another
    // login-specific problem. Keep the user on the login page.
    if (response.status === 401 && !isLoginRequest) {
      localStorage.removeItem("access_token");

      // Send the user back to login instead of leaving the
      // application displaying "Invalid or expired access token".
      if (window.location.pathname !== "/login") {
        window.location.replace("/login");
      }
    }

    throw new Error(detail);
  }

  return data as T;
}

// ============================================================
// APPROVALS API
// ============================================================

export type ApprovalStatus = "pending" | "approved" | "rejected";

export interface ApprovalRequest {
  _id: string;
  tenant_id: string;
  requested_by: string;
  requested_by_role: string;
  action: string;
  resource: string;
  reason: string;
  payload: Record<string, unknown>;
  required_role: string;
  status: ApprovalStatus | string;
  trace_id?: string;

  created_at: string;
  updated_at?: string;

  // Approval decision details
  approved_by?: string;
  approved_by_role?: string;
  approved_at?: string;
  approval_comment?: string;

  // Rejection decision details
  rejected_by?: string;
  rejected_by_role?: string;
  rejected_at?: string;
  rejection_comment?: string;
}

export interface ApprovalListResponse {
  success: boolean;
  count: number;
  limit?: number;
  skip?: number;
  status_filter?: ApprovalStatus | null;
  approvals: ApprovalRequest[];
}

export interface ApprovalActionResponse {
  success: boolean;
  approval_id: string;
  status: string;
  approved_by?: string;
  rejected_by?: string;
  approved_at?: string;
  rejected_at?: string;
}

export interface CreateApprovalPayload {
  action: string;
  resource: string;
  reason: string;
  payload: Record<string, unknown>;
  required_role: string;
  trace_id?: string;
}

export interface CreateApprovalResponse {
  success: boolean;
  approval_id: string;
  status: string;
}

export interface ApprovalListParams {
  status?: ApprovalStatus;
  limit?: number;
  skip?: number;
}

// GET /api/v1/approvals
// Without a status filter, the backend returns all statuses.
export async function getApprovals(
  params: ApprovalListParams = {}
): Promise<ApprovalListResponse> {
  const query = new URLSearchParams();

  if (params.status) {
    query.set("status", params.status);
  }

  query.set("limit", String(params.limit ?? 100));
  query.set("skip", String(params.skip ?? 0));

  return apiRequest<ApprovalListResponse>(
    `approvals?${query.toString()}`
  );
}

// POST /api/v1/approvals
export async function createApproval(
  data: CreateApprovalPayload
): Promise<CreateApprovalResponse> {
  return apiRequest<CreateApprovalResponse>("approvals", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// POST /api/v1/approvals/{approval_id}/approve
export async function approveRequest(
  approvalId: string,
  comment: string
): Promise<ApprovalActionResponse> {
  return apiRequest<ApprovalActionResponse>(
    `approvals/${encodeURIComponent(approvalId)}/approve`,
    {
      method: "POST",
      body: JSON.stringify({ comment }),
    }
  );
}

// POST /api/v1/approvals/{approval_id}/reject
export async function rejectRequest(
  approvalId: string,
  comment: string
): Promise<ApprovalActionResponse> {
  return apiRequest<ApprovalActionResponse>(
    `approvals/${encodeURIComponent(approvalId)}/reject`,
    {
      method: "POST",
      body: JSON.stringify({ comment }),
    }
  );
}

// ============================================================
// RISK ANALYSIS API
// ============================================================

export type RiskSeverity = "low" | "medium" | "high" | "critical";

export interface RiskItem {
  category: string;
  title: string;
  description: string;
  resource_type?: string;
  resource_id?: string;
  probability: number;
  impact: number;
  risk_score: number;
  severity: RiskSeverity | string;
  evidence?: Record<string, unknown>;
}

export interface RiskAssessment {
  _id?: string;
  assessment_id: string;
  tenant_id: string;
  total_risks: number;
  severity_summary: Record<RiskSeverity, number>;
  category_summary: Record<string, number>;
  risks: RiskItem[];
  source_summary: {
    inventory_records: number;
    supplier_records: number;
    purchase_orders: number;
    shipment_records: number;
  };
  created_at: string;
}

export interface RiskAssessmentResponse {
  success: boolean;
  message?: string;
  assessment: RiskAssessment;
}

export interface RiskAssessmentListResponse {
  success: boolean;
  count: number;
  limit: number;
  skip: number;
  assessments: RiskAssessment[];
}

export interface RiskSummaryResponse {
  success: boolean;
  has_assessment: boolean;
  assessment_id?: string | null;
  total_risks: number;
  severity_summary: Record<RiskSeverity, number>;
  category_summary: Record<string, number>;
  created_at?: string | null;
}

export interface RiskRecommendationResponse {
  success: boolean;
  assessment_id?: string | null;
  count: number;
  severity_filter?: string | null;
  recommendations: Array<{
    [key: string]: unknown;
  }>;
}

export interface CreateRiskScenarioPayload {
  name: string;
  description: string;
  category: string;
  resource_type: string;
  resource_id: string;
  probability: number;
  impact: number;
  assumptions: {
    disruption_duration_days: number;
    alternative_supplier_available: boolean;
  };
}

export interface RiskScenario {
  _id?: string;
  scenario_id: string;
  tenant_id: string;
  name: string;
  description: string;
  category: string;
  resource_type: string;
  resource_id: string;
  probability: number;
  impact: number;
  risk_score: number;
  severity: string;
  assumptions: Record<string, unknown>;
  recommendations: string[];
  simulation_type?: string;
  created_at: string;
}

export interface RiskScenarioCreateResponse {
  success: boolean;
  message?: string;
  scenario: RiskScenario;
}

export interface RiskScenarioListResponse {
  success: boolean;
  count: number;
  limit: number;
  skip: number;
  scenarios: RiskScenario[];
}

// POST /api/v1/risk/assess
export function runRiskAssessment(): Promise<RiskAssessmentResponse> {
  return apiRequest<RiskAssessmentResponse>("risk/assess", {
    method: "POST",
  });
}

// GET /api/v1/risk/assessments
export function getRiskAssessments(
  limit = 20,
  skip = 0
): Promise<RiskAssessmentListResponse> {
  const query = new URLSearchParams({
    limit: String(limit),
    skip: String(skip),
  });

  return apiRequest<RiskAssessmentListResponse>(
    `risk/assessments?${query.toString()}`
  );
}

// GET /api/v1/risk/summary
export function getRiskSummary(): Promise<RiskSummaryResponse> {
  return apiRequest<RiskSummaryResponse>("risk/summary");
}

// GET /api/v1/risk/assessments/{assessment_id}
export function getRiskAssessment(
  assessmentId: string
): Promise<{ success: boolean; assessment: RiskAssessment }> {
  return apiRequest(
    `risk/assessments/${encodeURIComponent(assessmentId)}`
  );
}

// GET /api/v1/recommendations
export function getRiskRecommendations(
  assessmentId?: string
): Promise<RiskRecommendationResponse> {
  const query = assessmentId
    ? `?assessment_id=${encodeURIComponent(assessmentId)}`
    : "";

  return apiRequest<RiskRecommendationResponse>(
    `recommendations${query}`
  );
}

// POST /api/v1/scenarios
export function createRiskScenario(
  payload: CreateRiskScenarioPayload
): Promise<RiskScenarioCreateResponse> {
  return apiRequest<RiskScenarioCreateResponse>("scenarios", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// GET /api/v1/scenarios
export function getRiskScenarios(
  limit = 20,
  skip = 0
): Promise<RiskScenarioListResponse> {
  const query = new URLSearchParams({
    limit: String(limit),
    skip: String(skip),
  });

  return apiRequest<RiskScenarioListResponse>(
    `scenarios?${query.toString()}`
  );
}

// GET /api/v1/scenarios/{scenario_id}
export function getRiskScenario(
  scenarioId: string
): Promise<{ success: boolean; scenario: RiskScenario }> {
  return apiRequest(
    `scenarios/${encodeURIComponent(scenarioId)}`
  );
}



// ============================================================
// AI COPILOT API
// ============================================================

export interface CopilotAgent {
  agent_name: string;
  description: string;
  available: boolean;
}

export interface CopilotCapabilitiesResponse {
  success: boolean;
  agents: CopilotAgent[];
}

export interface CopilotChatResponse {
  success: boolean;
  message: string;
  agent_name?: string;
  trace_id?: string;

  data?: {
    success?: boolean;
    tool_name?: string;
    result?: {
      message?: string;
      [key: string]: unknown;
    };
    idempotent_replay?: boolean;
  };

  tool_calls?: Array<{
    tool_name: string;
    arguments?: Record<string, unknown>;
  }>;

  error?: string | null;
}

// GET /api/v1/copilot/capabilities
export function getCopilotCapabilities(): Promise<CopilotCapabilitiesResponse> {
  return apiRequest<CopilotCapabilitiesResponse>(
    "copilot/capabilities"
  );
}


// POST /api/v1/copilot/chat
export function sendCopilotMessage(
  message: string
): Promise<CopilotChatResponse> {
  return apiRequest<CopilotChatResponse>("copilot/chat", {
    method: "POST",
    body: JSON.stringify({
      message: message.trim(),
    }),
  });
}