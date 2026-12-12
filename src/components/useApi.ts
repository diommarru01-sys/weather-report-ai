"use client";

/**
 * Single data-access point for the UI. Switching from sample data to the real
 * (FastAPI) REST API is one setting:
 *   NEXT_PUBLIC_API_MODE=live  and  NEXT_PUBLIC_API_BASE=http://localhost:8000
 * Default is "mock" (clearly labelled synthetic sample data).
 */
import { useEffect, useState } from "react";
import type {
  AirQualityForecast,
  HealthGuidance,
  ApiResponse,
  MunicipalReport,
  PriorityList,
  SourceAnalysis,
} from "@/lib/contracts";
import { mockAirCurrent } from "./mockData";
import { API_MODE, ApiFailure, apiGet } from "./api/client";
import { InvalidShape, normalizeCurrentAir } from "./api/normalize";
import type { CurrentAir } from "./api/types";
import { mockForecast, mockHealth } from "./mockForecast";
import { mockPriorities, mockReport, mockSources } from "./mockAnalysis";

/** Endpoints the backend really serves today. Everything else stays labelled sample data. */
const LIVE_PATHS: ReadonlySet<string> = new Set(["/api/air/current"]);
const isLive = (path: string) => API_MODE === "live" && LIVE_PATHS.has(path);

interface Endpoints {
  "/api/air/current": CurrentAir;
  "/api/analysis/sources": SourceAnalysis;
  "/api/analysis/priorities": PriorityList;
  "/api/air/forecast": AirQualityForecast;
  "/api/health-guidance": HealthGuidance;
  /** Served by POST in live mode (body: ReportRequest); GET in mock mode. */
  "/api/report": MunicipalReport;
}
type Path = keyof Endpoints;

const mocks: { [P in Path]: () => ApiResponse<Endpoints[P]> } = {
  "/api/air/current": mockAirCurrent,
  "/api/analysis/sources": mockSources,
  "/api/analysis/priorities": mockPriorities,
  "/api/air/forecast": mockForecast,
  "/api/health-guidance": mockHealth,
  "/api/report": mockReport,
};

export interface ApiState<T> {
  response: ApiResponse<T> | null;
  loading: boolean;
  error: string | null;
  /** True when the data on screen is the frontend's synthetic sample. */
  isSample: boolean;
  /** Re-request after a failure. */
  retry: () => void;
}

/**
 * One shared snapshot per session: every screen reads the same response for a
 * given endpoint, so numbers and timestamps cannot differ between tabs.
 * Failures are not cached, so "retry" really retries.
 */
type Result<T> = { response: ApiResponse<T> | null; error: string | null };
const cache = new Map<string, Promise<Result<unknown>>>();

async function fetchLive<P extends Path>(path: P): Promise<Result<Endpoints[P]>> {
  try {
    const res = await apiGet<Endpoints[P]>(path);
    if (path === "/api/air/current") {
      const data = normalizeCurrentAir(res.data as CurrentAir) as Endpoints[P];
      return { response: { ...res, data }, error: null };
    }
    return { response: res, error: null };
  } catch (e) {
    if (e instanceof ApiFailure || e instanceof InvalidShape) return { response: null, error: e.message };
    return { response: null, error: "Beklenmeyen bir hata oluştu." };
  }
}

function load<P extends Path>(path: P, force: boolean): Promise<Result<Endpoints[P]>> {
  if (force) cache.delete(path);
  const hit = cache.get(path);
  if (hit) return hit as Promise<Result<Endpoints[P]>>;
  const p: Promise<Result<Endpoints[P]>> = isLive(path)
    ? fetchLive(path)
    : Promise.resolve({ response: mocks[path](), error: null });
  p.then((r) => {
    if (r.error) cache.delete(path);
  });
  cache.set(path, p);
  return p;
}

export function useApi<P extends Path>(path: P): ApiState<Endpoints[P]> {
  const [tick, setTick] = useState(0);
  const [state, setState] = useState<ApiState<Endpoints[P]>>({
    response: null,
    loading: true,
    error: null,
    isSample: !isLive(path),
    retry: () => {},
  });

  useEffect(() => {
    let cancelled = false;
    load(path, tick > 0).then(({ response, error }) => {
      if (cancelled) return;
      setState({ response, loading: false, error, isSample: !isLive(path), retry: () => { setState((s) => ({ ...s, loading: true, error: null })); setTick((t) => t + 1); } });
    });
    return () => {
      cancelled = true;
    };
  }, [path, tick]);

  return state;
}
