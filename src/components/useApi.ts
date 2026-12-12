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
  AirQualitySnapshot,
  HealthGuidance,
  ApiResponse,
  MunicipalReport,
  PriorityList,
  SourceAnalysis,
} from "@/lib/contracts";
import { mockAirCurrent } from "./mockData";
import { mockForecast, mockHealth } from "./mockForecast";
import { mockPriorities, mockReport, mockSources } from "./mockAnalysis";

const MODE = process.env.NEXT_PUBLIC_API_MODE === "live" ? "live" : "mock";
const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

interface Endpoints {
  "/api/air/current": AirQualitySnapshot;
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
}

/**
 * One shared snapshot per session: every screen reads the same response for a
 * given endpoint, so numbers and timestamps cannot differ between tabs.
 * Failed requests are not cached, so a later visit can retry.
 */
const cache = new Map<string, Promise<ApiResponse<unknown> | null>>();

function load<P extends Path>(path: P, body?: unknown): Promise<ApiResponse<Endpoints[P]> | null> {
  const hit = cache.get(path);
  if (hit) return hit as Promise<ApiResponse<Endpoints[P]> | null>;
  let p: Promise<ApiResponse<Endpoints[P]> | null>;
  if (MODE === "mock") {
    p = Promise.resolve(mocks[path]());
  } else {
    const init: RequestInit | undefined =
      path === "/api/report"
        ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) }
        : undefined;
    p = fetch(`${BASE}${path}`, init)
      .then((r) => r.json() as Promise<ApiResponse<Endpoints[P]>>)
      .catch(() => null);
    p.then((r) => {
      if (r === null) cache.delete(path);
    });
  }
  cache.set(path, p);
  return p;
}

export function useApi<P extends Path>(path: P, body?: unknown): ApiState<Endpoints[P]> {
  const [state, setState] = useState<ApiState<Endpoints[P]>>({
    response: null,
    loading: true,
    error: null,
    isSample: MODE === "mock",
  });

  useEffect(() => {
    let cancelled = false;
    load(path, body).then((response) => {
      if (cancelled) return;
      setState({
        response,
        loading: false,
        error: response === null ? "Veri sunucusuna ulaşılamadı." : (response.error?.messageTr ?? null),
        isSample: MODE === "mock",
      });
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path]);

  return state;
}
