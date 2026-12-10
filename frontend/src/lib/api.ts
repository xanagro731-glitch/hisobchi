import { tg } from "./telegram";
import type { ParseResponse, Summary, Tx, TxDraft, User } from "../types";

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  // Signed Telegram initData - verified by the backend on every request.
  if (tg?.initData) headers.set("X-Telegram-Init-Data", tg.initData);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "network");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  me: () => request<User>("/api/me"),
  updateMe: (patch: Partial<Pick<User, "language" | "currency" | "auto_save" | "onboarded">>) => request<User>("/api/me", json("PATCH", patch)),
  summary: () => request<Summary>("/api/summary"),
  listTx: (params: { limit?: number; offset?: number; type?: string } = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && q.set(k, String(v)));
    return request<{ items: Tx[]; total: number }>(`/api/transactions?${q}`);
  },
  createTx: (draft: TxDraft) => request<Tx>("/api/transactions", json("POST", draft)),
  updateTx: (id: number, patch: Partial<TxDraft>) => request<Tx>(`/api/transactions/${id}`, json("PATCH", patch)),
  deleteTx: (id: number) => request<void>(`/api/transactions/${id}`, { method: "DELETE" }),
  parseVoice: (audio: Blob, filename: string) => {
    const fd = new FormData();
    fd.append("file", audio, filename);
    return request<ParseResponse>("/api/voice/parse", { method: "POST", body: fd });
  },
  parseText: (text: string) => request<ParseResponse>("/api/parse/text", json("POST", { text })),
  connectSheet: (url: string) => request<{ user: User; exported: number }>("/api/sheets/connect", json("POST", { url })),
  disconnectSheet: () => request<User>("/api/sheets", { method: "DELETE" }),
  syncSheet: () => request<{ exported: number }>("/api/sheets/sync", { method: "POST" }),
};
