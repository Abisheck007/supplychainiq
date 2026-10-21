
import { apiRequest } from "./api";

export interface ToolExecutionResponse<T = unknown> {
  success: boolean;
  tool_name: string;
  result: T;
  idempotent_replay?: boolean;
}

export function executeTool<T = unknown>(
  toolName: string,
  args: Record<string, unknown>,
  idempotencyKey?: string
): Promise<ToolExecutionResponse<T>> {
  return apiRequest<ToolExecutionResponse<T>>(
    "/tools/execute",
    {
      method: "POST",
      body: JSON.stringify({
        tool_name: toolName,
        arguments: args,
      }),
      ...(idempotencyKey ? { idempotencyKey } : {}),
    }
  );
}
