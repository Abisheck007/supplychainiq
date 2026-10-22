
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
