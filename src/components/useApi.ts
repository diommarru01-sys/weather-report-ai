"use client";

/**
 * Single data-access point for the UI. Switching from sample data to the real
 * (FastAPI) REST API is one setting:
 *   NEXT_PUBLIC_API_MODE=live  and  NEXT_PUBLIC_API_BASE=http://localhost:8000
 * Default is "mock" (clearly labelled synthetic sample data).
 */
import { useCallback, useEffect, useSyncExternalStore } from "react";
import type {
  AirQualityForecast,
  ApiResponse,
  MunicipalReport,
  PriorityList,
  SourceAnalysis,
} from "@/lib/contracts";
import { mockAirCurrent } from "./mockData";
import { API_MODE, ApiFailure, apiGet } from "./api/client";
import { InvalidShape, normalizeCurrentAir, normalizeForecast, normalizePriorities, normalizeReport, normalizeSources } from "./api/normalize";
import type { CurrentAir } from "./api/types";
import { mockForecast } from "./mockForecast";
import { mockPriorities, mockReport, mockSources } from "./mockAnalysis";

/** Endpoints the backend really serves today. Everything else stays labelled sample data. */
const LIVE_PATHS: ReadonlySet<string> = new Set([
  "/api/air/current",
  "/api/air/forecast",
  "/api/analysis/sources",
  "/api/analysis/priorities",
  "/api/report", // GET (verified in backend source)
]);
const isLive = (path: string) => API_MODE === "live" && LIVE_PATHS.has(path);

interface Endpoints {
  "/api/air/current": CurrentAir;
  "/api/analysis/sources": SourceAnalysis;
  "/api/analysis/priorities": PriorityList;
  "/api/air/forecast": AirQualityForecast;
  "/api/report": MunicipalReport;
}
type Path = keyof Endpoints;

const mocks: { [P in Path]: () => ApiResponse<Endpoints[P]> } = {
  "/api/air/current": mockAirCurrent,
  "/api/analysis/sources": mockSources,
  "/api/analysis/priorities": mockPriorities,
  "/api/air/forecast": mockForecast,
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
 * One shared store per endpoint (useSyncExternalStore): every screen and the
 * header read the same response, so values, timestamps, errors and retries are
 * identical everywhere. A retry from any screen updates all of them.
 * Failures are never replaced by sample data in live mode.
 */
interface Snap<T> {
  response: ApiResponse<T> | null;
  loading: boolean;
  error: string | null;
}
interface Entry {
  snap: Snap<unknown>;
  listeners: Set<() => void>;
  started: boolean;
  run: number;
}
const LOADING: Snap<never> = { response: null, loading: true, error: null };
const entries = new Map<string, Entry>();

function entry(path: string): Entry {
  let e = entries.get(path);
  if (!e) {
    e = { snap: LOADING, listeners: new Set(), started: false, run: 0 };
    entries.set(path, e);
  }
  return e;
}

async function fetchLive<P extends Path>(path: P): Promise<Snap<Endpoints[P]>> {
  try {
    const res = await apiGet<Endpoints[P]>(path);
    const norm: { [K in Path]: (d: Endpoints[K]) => Endpoints[K] } = {
      "/api/air/current": normalizeCurrentAir,
      "/api/air/forecast": normalizeForecast,
      "/api/analysis/sources": normalizeSources,
      "/api/analysis/priorities": normalizePriorities,
      "/api/report": normalizeReport,
    };
    const data = norm[path](res.data as Endpoints[P]);
    return { response: { ...res, data }, loading: false, error: null };
  } catch (e) {
    if (e instanceof ApiFailure || e instanceof InvalidShape) return { response: null, loading: false, error: e.message };
    return { response: null, loading: false, error: "Beklenmeyen bir hata oluştu." };
  }
}

function start<P extends Path>(path: P) {
  const e = entry(path);
  const run = ++e.run;
  e.started = true;
  e.snap = LOADING;
  e.listeners.forEach((l) => l());
  const job: Promise<Snap<Endpoints[P]>> = isLive(path)
    ? fetchLive(path)
    : Promise.resolve({ response: mocks[path](), loading: false, error: null });
  job.then((snap) => {
    if (run !== e.run) return; // a newer request superseded this one
    e.snap = snap;
    e.listeners.forEach((l) => l());
  });
}

export function useApi<P extends Path>(path: P): ApiState<Endpoints[P]> {
  const e = entry(path);
  const subscribe = useCallback(
    (l: () => void) => {
      e.listeners.add(l);
      return () => {
        e.listeners.delete(l);
      };
    },
    [e],
  );
  const snap = useSyncExternalStore(subscribe, () => e.snap, () => LOADING) as Snap<Endpoints[P]>;

  useEffect(() => {
    if (!e.started) start(path);
  }, [e, path]);

  const retry = useCallback(() => start(path), [path]);
  return { ...snap, isSample: !isLive(path), retry };
}
