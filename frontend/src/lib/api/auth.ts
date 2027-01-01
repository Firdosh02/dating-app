import { api, setToken } from "./client";
import type { TokenResponse } from "@/types/api";

export async function authenticate(path: "/auth/login" | "/auth/register", body: Record<string, string>) {
  const result = await api<TokenResponse>(path, { method: "POST", body: JSON.stringify(body) });
  setToken(result.access_token);
  return result;
}
