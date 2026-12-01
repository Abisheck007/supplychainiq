
import { apiRequest } from "./api";

export interface PurchaseReplenishmentPayload {
  product_id: string;
  supplier_id: string;
  quantity: number;
  /** Unit price in INR (workflow input only). */
  amount: number;
}

export interface WorkflowStep {
  step_id: string;
  agent_name: string;
  status: string;
  input?: Record<string, unknown>;
  output?: Record<string, unknown> | null;
  error?: string | null;
}

export interface WorkflowProposal {
  supplier_id: string;
  product_id: string;
  quantity: number;
  amount: number;
  unit_price?: number;
  total_amount?: number;
  pricing_version?: number;
  status?: string;
}

export interface WorkflowExecutionResponse {
  success: boolean;
  workflow_id: string;
  status: string;
  approval_id: string;
  proposal: WorkflowProposal;
  message: string;
  trace_id?: string;
}

export interface WorkflowRecord {
  _id: string;
  workflow_id: string;
  workflow_name: string;
  tenant_id: string;
  user_id: string;
  status: string;
  trace_id?: string;
  steps: WorkflowStep[];
  approval_id?: string | null;
  approval_status?: string;
  purchase_order?: WorkflowPurchaseOrder | null;
  purchase_order_id?: string;
  created_at: string;
  updated_at?: string;
  approved_at?: string;
  approved_by?: string;
  completed_at?: string;
  error?: string;
}

export interface WorkflowListResponse {
  success: boolean;
  count: number;
  workflows: WorkflowRecord[];
}

export interface WorkflowDetailResponse {
  success: boolean;
  workflow: WorkflowRecord;
}

// POST /api/v1/workflows/execute
export function executeWorkflow(
  payload: PurchaseReplenishmentPayload
): Promise<WorkflowExecutionResponse> {
  return apiRequest<WorkflowExecutionResponse>("workflows/execute", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// GET /api/v1/workflows
export function getWorkflows(
  limit = 20
): Promise<WorkflowListResponse> {
  const query = new URLSearchParams({
    limit: String(limit),
  });

  return apiRequest<WorkflowListResponse>(
    `workflows?${query.toString()}`
  );
}

// GET /api/v1/workflows/{workflow_id}
export function getWorkflow(
  workflowId: string
): Promise<WorkflowDetailResponse> {
  return apiRequest<WorkflowDetailResponse>(
    `workflows/${encodeURIComponent(workflowId)}`
  );
}



export interface ResumeWorkflowResponse {
  success: boolean;
  workflow_id: string;
  status: string;
  approval_id: string;
  purchase_order: {
    purchase_order_id: string;
    tenant_id: string;
    supplier_id: string;
    product_id: string;
    quantity: number;
    amount: number;
    currency?: string;
    status: string;
    created_at?: string;
    updated_at?: string;
    _id?: string;
  };
  message: string;
  idempotent_replay?: boolean;
}

// POST /api/v1/workflows/{workflow_id}/resume
export function resumeWorkflow(
  workflowId: string
): Promise<ResumeWorkflowResponse> {
  return apiRequest<ResumeWorkflowResponse>(
    `workflows/${encodeURIComponent(workflowId)}/resume`,
    {
      method: "POST",
    }
  );
}

export interface WorkflowPurchaseOrder {
  purchase_order_id: string;
  tenant_id: string;
  supplier_id: string;
  product_id: string;
  quantity: number;
  amount: number;
  currency?: string;
  status: string;
  created_at?: string;
  updated_at?: string;
  _id?: string;
}
