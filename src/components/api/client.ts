/**
 * Central REST client for the FastAPI backend.
 *
 * Config (frontend env, see frontend.env.example):
 *   NEXT_PUBLIC_API_MODE = "live" | "mock"   (default "mock")
 *   NEXT_PUBLIC_API_BASE = backend origin    (default http://127.0.0.1:8000 in live mode)
 *
 * Failures are returned as typed errors; they are NEVER replaced with sample data.
 */
import type { ApiResponse } from "@/lib/contracts";

export const API_MODE: "live" | "mock" = process.env.NEXT_PUBLIC_API_MODE === "live" ? "live" : "mock";
export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
const TIMEOUT_MS = 15_000;

export type ApiFailureKind =
  | "network" // backend unreachable / CORS / connection refused
  | "timeout"
  | "http" // non-2xx without a usable envelope
  | "invalid_json"
  | "envelope_error"; // backend answered with ok:false

export class ApiFailure extends Error {
  constructor(
    public kind: ApiFailureKind,
    public messageTr: string,
    public status?: number,
    public code?: string,
  ) {
    super(messageTr);
  }
}

function isEnvelope(x: unknown): x is ApiResponse<unknown> {
  return typeof x === "object" && x !== null && "ok" in x && "data" in x && "error" in x;
}

/** GET a contract endpoint (query string may be part of `path`) and return its envelope, or throw ApiFailure. */
export async function apiGet<T>(path: string): Promise<ApiResponse<T>> {
  return request<T>(path, { headers: { Accept: "application/json" } });
}

/** POST a JSON body (used by /api/simulation). */
export async function apiPost<T>(path: string, body: unknown): Promise<ApiResponse<T>> {
  return request<T>(path, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function request<T>(path: string, init: RequestInit): Promise<ApiResponse<T>> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...init, signal: ctrl.signal });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError")
      throw new ApiFailure("timeout", "Sunucu zamanında yanıt vermedi. Lütfen tekrar deneyin.");
    throw new ApiFailure("network", `Veri sunucusuna ulaşılamadı (${API_BASE}). Backend çalışıyor mu?`);
  } finally {
    clearTimeout(timer);
  }

  let json: unknown;
  try {
    json = await res.json();
  } catch {
    throw new ApiFailure("invalid_json", "Sunucudan okunamayan bir yanıt geldi.", res.status);
  }

  if (isEnvelope(json)) {
    if (!json.ok || json.data === null)
      throw new ApiFailure("envelope_error", json.error?.messageTr ?? "Sunucu veri döndüremedi.", res.status, json.error?.code);
    return json as ApiResponse<T>;
  }
  if (res.status === 422)
    throw new ApiFailure("http", "Gönderilen değerler backend'in kabul ettiği aralığın dışında (HTTP 422).", 422);
  throw new ApiFailure("http", `Sunucu beklenmeyen bir yanıt verdi (HTTP ${res.status}).`, res.status);
}
