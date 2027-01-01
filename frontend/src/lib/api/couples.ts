import { api } from "./client";
import type { Couple } from "@/types/api";
export const getCouple = () => api<Couple>("/couples/me");
export const createCouple = (name: string) => api<Couple>("/couples", { method: "POST", body: JSON.stringify({ name }) });
export const getInvite = () => api<{ id: string; invite_code: string }>("/couples/invite", { method: "POST" });
export const acceptInvite = (invite_code: string) => api<Couple>("/couples/accept", { method: "POST", body: JSON.stringify({ invite_code }) });
