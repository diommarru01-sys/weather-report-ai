"use client";

/**
 * Central state for the scenario panel: every manual input, the deterministic
 * /api/simulation result and the (future) GPT analysis live here, so any card
 * reads the same snapshot. No data is invented: results appear only when the
 * backend returns them.
 */
import { useSyncExternalStore } from "react";
import type {
  HourWeatherCompact, OutdoorActivity, SimulationAnalysisRequest, SimulationAnalysisResponse,
  SimulationInput, SimulationRequest, SimulationResult, EaqiCategoryId, ISODateTime,
} from "@/lib/contracts";
import { CONTRACT_VERSION } from "@/lib/contracts";
import { ApiFailure, apiPost } from "./api/client";
import { InvalidShape, normalizeAnalysis, normalizeSimulation } from "./api/normalize";

export type NumKey = "temperature" | "windSpeed" | "precipitation" | "trafficFactor" | "industryFactor";
export const FIELDS: ReadonlyArray<{ key: NumKey; label: string; min: number; max: number; step: number; assumption?: boolean }> = [
  { key: "temperature", label: "Sıcaklık (°C)", min: -60, max: 60, step: 0.5 },
  { key: "windSpeed", label: "Rüzgâr hızı (km/sa)", min: 0, max: 200, step: 1 },
  { key: "precipitation", label: "Yağış (mm)", min: 0, max: 500, step: 0.1 },
  { key: "trafficFactor", label: "Trafik katsayısı (varsayım)", min: 0, max: 10, step: 0.1, assumption: true },
  { key: "industryFactor", label: "Sanayi katsayısı (varsayım)", min: 0, max: 10, step: 0.1, assumption: true },
];

export interface Baseline {
  dataTime: ISODateTime | null;
  weather: HourWeatherCompact | null;
  eaqi: number | null;
  eaqiCategoryId: EaqiCategoryId | null;
}
type Async<T> = { status: "idle" | "loading" | "ok" | "error"; data: T | null; error: string | null; unavailable?: boolean; usedFallback?: boolean };

interface State {
  raw: Partial<Record<NumKey, string>>; // text the user typed; absent = live baseline value
  activity: OutdoorActivity;
  local: Async<SimulationResult>;
  analysis: Async<SimulationAnalysisResponse>;
}
const initial = (): State => ({
  raw: {}, activity: "default",
  local: { status: "idle", data: null, error: null },
  analysis: { status: "idle", data: null, error: null },
});

let state: State = initial();
const listeners = new Set<() => void>();
const set = (patch: Partial<State>) => { state = { ...state, ...patch }; listeners.forEach((l) => l()); };
const sub = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };
const SERVER = initial();
export const useSimulation = () => useSyncExternalStore(sub, () => state, () => SERVER);

export const setField = (k: NumKey, v: string) => set({ raw: { ...state.raw, [k]: v }, local: state.local, analysis: state.analysis });
export const setActivity = (a: OutdoorActivity) => set({ activity: a });
export const resetSimulation = () => set(initial());

/** Parse the raw text into the typed contract input; `baseline` values count as "unchanged" (null). */
export function buildInput(s: State, base: Partial<Record<NumKey, number | null>>): { input: SimulationInput; error: string | null } {
  const input: SimulationInput = { temperature: null, windSpeed: null, precipitation: null, activity: s.activity, trafficFactor: null, industryFactor: null };
  for (const f of FIELDS) {
    const raw = (s.raw[f.key] ?? "").trim();
    if (raw === "") continue;
    const n = Number(raw.replace(",", "."));
    if (!Number.isFinite(n) || n < f.min || n > f.max) return { input, error: `${f.label} ${f.min} ile ${f.max} arasında olmalı.` };
    if (n !== (base[f.key] ?? null)) input[f.key] = n;
  }
  return { input, error: null };
}

const msg = (e: unknown) => (e instanceof ApiFailure || e instanceof InvalidShape ? e.message : "Beklenmeyen bir hata oluştu.");

/** Deterministic what-if (GET-free): only changed weather fields are sent; traffic/industry are not used here. */
export async function runLocal(input: SimulationInput) {
  const body: SimulationRequest = {};
  if (input.temperature != null) body.temperature = input.temperature;
  if (input.windSpeed != null) body.windSpeed = input.windSpeed;
  if (input.precipitation != null) body.precipitation = input.precipitation;
  set({ local: { status: "loading", data: null, error: null } });
  try {
    const r = await apiPost<SimulationResult>("/api/simulation", body);
    set({ local: { status: "ok", data: normalizeSimulation(r.data as SimulationResult), error: null, usedFallback: r.usedFallback } });
  } catch (e) {
    set({ local: { status: "error", data: null, error: msg(e) } });
  }
}

/** Sends ALL current scenario inputs to the proposed POST /api/simulation/analyze. */
export async function analyzeScenario(input: SimulationInput, baseline: Baseline) {
  const req: SimulationAnalysisRequest = { contractVersion: CONTRACT_VERSION, language: "tr", input, baseline, localResult: state.local.data };
  set({ analysis: { status: "loading", data: null, error: null } });
  try {
    const r = await apiPost<SimulationAnalysisResponse>("/api/simulation/analyze", req);
    set({ analysis: { status: "ok", data: normalizeAnalysis(r.data as SimulationAnalysisResponse), error: null, usedFallback: r.usedFallback } });
  } catch (e) {
    if (e instanceof ApiFailure && (e.status === 404 || e.status === 405))
      set({ analysis: { status: "error", data: null, unavailable: true, error: "Yapay zekâ analiz uç noktası (POST /api/simulation/analyze) backend'de henüz yok. Girdiler gönderilmeye hazır; sonuç üretilmedi." } });
    else set({ analysis: { status: "error", data: null, error: msg(e) } });
  }
}
