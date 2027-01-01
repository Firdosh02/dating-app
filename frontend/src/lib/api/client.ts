const API_URL =
  typeof window !== "undefined" && window.location.hostname !== "localhost" && window.location.hostname !== "127.0.0.1"
    ? "/api/v1"
    : process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";
const TOKEN_KEY = "togetherai_session_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  window.sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  window.sessionStorage.removeItem(TOKEN_KEY);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
  } catch {
    throw new Error("Could not reach TogetherAI. Check that the API is running and try again.");
  }
  if (response.status === 401 && typeof window !== "undefined") {
    clearToken();
    if (!location.pathname.startsWith("/login")) location.assign("/login?expired=1");
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body ? (body as { detail: unknown }).detail : null;
    throw new Error(typeof detail === "string" ? detail : "Something went wrong. Please try again.");
  }
  return response.json() as Promise<T>;
}
