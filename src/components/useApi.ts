"use client";

/**
 * Single data-access point for the UI. Switching from sample data to the real
 * (FastAPI) REST API is one setting:
 *   NEXT_PUBLIC_API_MODE=live  and  NEXT_PUBLIC_API_BASE=http://localhost:8000
 * Default is "mock" (clearly labelled synthetic sample data).
 */
import { useEffect, useState } from "react";
import type { AirQualitySnapshot, ApiResponse } from "@/lib/contracts";
import { mockAirCurrent } from "./mockData";

const MODE = process.env.NEXT_PUBLIC_API_MODE === "live" ? "live" : "mock";
const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

interface Endpoints {
  "/api/air/current": AirQualitySnapshot;
}
type Path = keyof Endpoints;

const mocks: { [P in Path]: () => ApiResponse<Endpoints[P]> } = {
  "/api/air/current": mockAirCurrent,
};

export interface ApiState<T> {
  response: ApiResponse<T> | null;
  loading: boolean;
  error: string | null;
  /** True when the data on screen is the frontend's synthetic sample. */
  isSample: boolean;
}

export function useApi<P extends Path>(path: P): ApiState<Endpoints[P]> {
  const [state, setState] = useState<ApiState<Endpoints[P]>>({
    response: null,
    loading: true,
    error: null,
    isSample: MODE === "mock",
  });

  useEffect(() => {
    let cancelled = false;
    if (MODE === "mock") {
      const t = setTimeout(() => {
        if (!cancelled)
          setState({ response: mocks[path](), loading: false, error: null, isSample: true });
      }, 150);
      return () => {
        cancelled = true;
        clearTimeout(t);
      };
    }
    fetch(`${BASE}${path}`)
      .then((r) => r.json() as Promise<ApiResponse<Endpoints[P]>>)
      .then((response) => {
        if (!cancelled)
          setState({ response, loading: false, error: response.error?.messageTr ?? null, isSample: false });
      })
      .catch(() => {
        if (!cancelled)
          setState({ response: null, loading: false, error: "Veri sunucusuna ulaşılamadı.", isSample: false });
      });
    return () => {
      cancelled = true;
    };
  }, [path]);

  return state;
}
