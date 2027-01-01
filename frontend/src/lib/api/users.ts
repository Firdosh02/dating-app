import { api } from "./client";
import type { User } from "@/types/api";
export const getMe = () => api<User>("/users/me");
export const updateMe = (display_name: string) => api<User>("/users/me", { method: "PATCH", body: JSON.stringify({ display_name }) });
export const updateInterests = (interests: string[]) => api<User>("/users/interests", { method: "PUT", body: JSON.stringify({ interests }) });
