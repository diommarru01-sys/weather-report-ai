"use client";

/**
 * Live-only data hook for the extra endpoints (lifestyle, outdoor-hours, history).
 * Unlike useApi there is NO synthetic sample: in mock mode `available` is false and
 * the UI says the feature needs the live backend. Failures are never replaced by data.
 * One shared store per full URL (path + query), so repeated use shows the same snapshot.
 */
import { useCallback, useEffect, useSyncExternalStore } from "react";
import type { ApiResponse } from "@/lib/contracts";
import { API_MODE, ApiFailure, apiGet } from "./api/client";
import { InvalidShape } from "./api/normalize";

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
const IDLE: Snap<never> = { response: null, loading: false, error: null };
const entries = new Map<string, Entry>();

function entry(url: string): Entry {
  let e = entries.get(url);
  if (!e) {
    e = { snap: LOADING, listeners: new Set(), started: false, run: 0 };
    entries.set(url, e);
  }
  return e;
}

function start<T>(url: string, normalize: (d: T) => T) {
  const e = entry(url);
  const run = ++e.run;
  e.started = true;
  e.snap = LOADING;
  e.listeners.forEach((l) => l());
  apiGet<T>(url)
    .then((res): Snap<T> => ({ response: { ...res, data: normalize(res.data as T) }, loading: false, error: null }))
    .catch((err): Snap<T> => ({
      response: null,
      loading: false,
      error: err instanceof ApiFailure || err instanceof InvalidShape ? err.message : "Beklenmeyen bir hata oluştu.",
    }))
    .then((snap) => {
      if (run !== e.run) return;
      e.snap = snap;
      e.listeners.forEach((l) => l());
    });
}

export interface LiveState<T> extends Snap<T> {
  /** false in mock mode or when `url` is null: nothing was requested. */
  available: boolean;
  retry: () => void;
}

export function useLiveApi<T>(url: string | null, normalize: (d: T) => T): LiveState<T> {
  const active = API_MODE === "live" && url !== null;
  const e = entry(active ? url : "__idle__");
  const subscribe = useCallback(
    (l: () => void) => {
      e.listeners.add(l);
      return () => {
        e.listeners.delete(l);
      };
    },
    [e],
  );
  const snap = useSyncExternalStore(subscribe, () => (active ? e.snap : IDLE), () => (active ? LOADING : IDLE)) as Snap<T>;
  useEffect(() => {
    if (active && !e.started) start(url, normalize);
    // normalize is a stable module-level function
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, url, e]);
  const retry = useCallback(() => {
    if (active) start(url, normalize);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, url]);
  return { ...snap, available: active, retry };
}
