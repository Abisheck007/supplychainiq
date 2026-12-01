import { apiRequest } from "./api";

export interface AdminInfo {
  email: string;
  full_name: string;
  tenant_id: string;
}

export interface AppSettings {
  app_name: string;
  app_env: string;
  debug: boolean;
  api_v1_prefix: string;
  access_token_expire_minutes: number;
  jwt_algorithm: string;
  mongo_db_name: string;
  admin: AdminInfo;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export interface ChangePasswordResponse {
  message: string;
}

// GET /api/v1/settings
export function getSettings(): Promise<AppSettings> {
  return apiRequest<AppSettings>("settings");
}

// POST /api/v1/settings/change-password
export function changePassword(
  payload: ChangePasswordPayload
): Promise<ChangePasswordResponse> {
  return apiRequest<ChangePasswordResponse>("settings/change-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
