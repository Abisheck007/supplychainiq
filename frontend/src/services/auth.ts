
import { apiRequest } from "./api";

export interface LoginRequest {
  email: string;
  password: string;
  tenant_id: string;
}

interface LoginResponse {
  access_token: string;
}

export async function login(
  credentials: LoginRequest
): Promise<LoginResponse> {
  const response = await apiRequest<LoginResponse>(
    "/auth/login",
    {
      method: "POST",
      body: JSON.stringify(credentials),
    }
  );

  localStorage.setItem("access_token", response.access_token);
  return response;
}

export function logout(): void {
  localStorage.removeItem("access_token");
}
