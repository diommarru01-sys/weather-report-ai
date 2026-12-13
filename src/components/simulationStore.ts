"use client";

/**
 * Central state for the scenario panel: all 13 manual inputs + activity, the
 * deterministic /api/simulation result and the GPT analysis live here, so every
 * card reads the same snapshot. No data is invented: results appear only when the
 * backend returns them. ANY input change / preset / reset clears old results and
 * invalidates in-flight requests (`version` guard), so stale results never leak in.
 */
import { useSyncExternalStore } from "react";
import type {
  EaqiCategoryId, ISODateTime, HourWeatherCompact, OutdoorActivity, Pollutant,
  SimulationAnalysisRequest, SimulationAnalysisResponse, SimulationInput, SimulationRequest, SimulationResult,
} from "@/lib/contracts";
import { CONTRACT_VERSION } from "@/lib/contracts";
import { ApiFailure, apiPost } from "./api/client";
import { POLLUTANT_NAMES } from "./pollutantInfo";
import { InvalidShape, normalizeAnalysis, normalizeSimulation } from "./api/normalize";

export type NumKey =
  | "temperature" | "humidity" | "windSpeed" | "windDirection" | "precipitation"
  | "pm2_5" | "pm10" | "no2" | "so2" | "co" | "o3" | "trafficFactor" | "industryFactor";
export type Group = "weather" | "pollutant" | "assumption";

export interface FieldDef {
  key: NumKey; label: string; unit: string; group: Group;
  /** Accepted range (validation). */
  min: number; max: number; step: number;
  /** Slider range (UI only; may be narrower than the accepted range). */
  sliderMax: number;
  /** Sent to the deterministic /api/simulation too (it only accepts these three). */
  local?: boolean;
}
export const FIELDS: ReadonlyArray<FieldDef> = [
  { key: "temperature", label: "Sıcaklık", unit: "°C", group: "weather", min: -60, max: 60, step: 0.5, sliderMax: 60, local: true },
  { key: "humidity", label: "Nem", unit: "%", group: "weather", min: 0, max: 100, step: 1, sliderMax: 100 },
  { key: "windSpeed", label: "Rüzgâr hızı", unit: "km/sa", group: "weather", min: 0, max: 200, step: 1, sliderMax: 100, local: true },
  { key: "windDirection", label: "Rüzgâr yönü (geldiği yön)", unit: "°", group: "weather", min: 0, max: 360, step: 5, sliderMax: 360 },
  { key: "precipitation", label: "Yağış", unit: "mm", group: "weather", min: 0, max: 500, step: 0.1, sliderMax: 50, local: true },
  { key: "pm2_5", label: POLLUTANT_NAMES.pm2_5, unit: "µg/m³", group: "pollutant", min: 0, max: 1000, step: 1, sliderMax: 300 },
  { key: "pm10", label: POLLUTANT_NAMES.pm10, unit: "µg/m³", group: "pollutant", min: 0, max: 2000, step: 1, sliderMax: 500 },
  { key: "no2", label: POLLUTANT_NAMES.no2, unit: "µg/m³", group: "pollutant", min: 0, max: 2000, step: 1, sliderMax: 400 },
  { key: "so2", label: POLLUTANT_NAMES.so2, unit: "µg/m³", group: "pollutant", min: 0, max: 2000, step: 1, sliderMax: 500 },
  { key: "co", label: POLLUTANT_NAMES.co, unit: "µg/m³", group: "pollutant", min: 0, max: 50000, step: 50, sliderMax: 10000 },
  { key: "o3", label: POLLUTANT_NAMES.o3, unit: "µg/m³", group: "pollutant", min: 0, max: 1000, step: 1, sliderMax: 400 },
  { key: "trafficFactor", label: "Trafik yoğunluğu (varsayım)", unit: "0–10", group: "assumption", min: 0, max: 10, step: 0.5, sliderMax: 10 },
  { key: "industryFactor", label: "Sanayi faaliyet seviyesi (varsayım)", unit: "0–10", group: "assumption", min: 0, max: 10, step: 0.5, sliderMax: 10 },
];
export const POLLUTANT_KEYS = ["pm2_5", "pm10", "no2", "so2", "co", "o3"] as const satisfies ReadonlyArray<Pollutant>;

export interface Baseline {
  dataTime: ISODateTime | null;
  weather: HourWeatherCompact | null;
  humidity: number | null;
  pollutants: Record<Pollutant, number | null> | null;
  eaqi: number | null;
  eaqiCategoryId: EaqiCategoryId | null;
}

/** Hypothetical presets. Values are ASSUMPTIONS for what-if exploration, not measurements or forecasts. */
export interface Preset { id: string; label: string; descTr: string; values: Record<NumKey, number> }
export const PRESETS: ReadonlyArray<Preset> = [
  { id: "winter-night", label: "Yoğun kış gecesi", descTr: "Soğuk, durgun, nemli gece; ısınma kaynaklı birikim varsayımı.",
    values: { temperature: -4, humidity: 85, windSpeed: 1.5, windDirection: 180, precipitation: 0, pm2_5: 65, pm10: 90, no2: 55, so2: 30, co: 900, o3: 10, trafficFactor: 3, industryFactor: 3 } },
  { id: "heavy-traffic", label: "Yoğun şehir trafiği", descTr: "Hafif rüzgârlı gün; yüksek trafik yoğunluğu varsayımı.",
    values: { temperature: 12, humidity: 60, windSpeed: 6, windDirection: 270, precipitation: 0, pm2_5: 30, pm10: 45, no2: 90, so2: 8, co: 700, o3: 40, trafficFactor: 9, industryFactor: 3 } },
  { id: "industrial", label: "Sanayi kaynaklı kirlilik", descTr: "Yüksek sanayi faaliyeti varsayımı; belirli bir tesisi işaret etmez.",
    values: { temperature: 15, humidity: 55, windSpeed: 8, windDirection: 45, precipitation: 0, pm2_5: 35, pm10: 60, no2: 40, so2: 80, co: 500, o3: 50, trafficFactor: 3, industryFactor: 9 } },
  { id: "clean-air", label: "Temiz hava", descTr: "Rüzgârlı, havalanmış gün; düşük kirletici varsayımı.",
    values: { temperature: 18, humidity: 50, windSpeed: 15, windDirection: 250, precipitation: 1, pm2_5: 4, pm10: 8, no2: 10, so2: 3, co: 150, o3: 60, trafficFactor: 1, industryFactor: 1 } },
];

type Async<T> = { status: "idle" | "loading" | "ok" | "error"; data: T | null; error: string | null; unavailable?: boolean; usedFallback?: boolean; req?: SimulationAnalysisRequest };

interface State {
  raw: Partial<Record<NumKey, string>>; // text the user typed; absent = live baseline value
  activity: OutdoorActivity;
  preset: string | null;
  /** Increments on every input change; async results from an older version are dropped. */
  version: number;
  local: Async<SimulationResult>;
  analysis: Async<SimulationAnalysisResponse>;
  /** True when a result existed and was cleared because inputs changed. */
  cleared: boolean;
}
const idle = { status: "idle", data: null, error: null } as const;
const initial = (version = 0): State => ({ raw: {}, activity: "default", preset: null, version, local: idle, analysis: idle, cleared: false });

let state: State = initial();
const listeners = new Set<() => void>();
const commit = (s: State) => { state = s; listeners.forEach((l) => l()); };
const sub = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };
const SERVER = initial();
export const useSimulation = () => useSyncExternalStore(sub, () => state, () => SERVER);

/** Any input change: new version, old results + in-flight requests invalidated. */
function invalidate(patch: Partial<State>) {
  const had = state.local.data != null || state.analysis.data != null || state.local.status === "loading" || state.analysis.status === "loading" || state.cleared;
  commit({ ...state, ...patch, version: state.version + 1, local: idle, analysis: idle, cleared: had });
}

export const setField = (k: NumKey, v: string) => invalidate({ raw: { ...state.raw, [k]: v }, preset: null });
export const setActivity = (a: OutdoorActivity) => invalidate({ activity: a });
export const applyPreset = (id: string) => {
  const p = PRESETS.find((x) => x.id === id);
  if (!p) return;
  const raw: Partial<Record<NumKey, string>> = {};
  for (const f of FIELDS) raw[f.key] = String(p.values[f.key]);
  invalidate({ raw, preset: id });
};
export const resetSimulation = () => commit(initial(state.version + 1));

/** Parse raw text into the typed 13-variable input; baseline values count as "unchanged" (null). */
export function buildInput(s: Pick<State, "raw" | "activity">, base: Partial<Record<NumKey, number | null>>): { input: SimulationInput; error: string | null } {
  const input: SimulationInput = {
    temperature: null, humidity: null, windSpeed: null, windDirection: null, precipitation: null,
    pm2_5: null, pm10: null, no2: null, so2: null, co: null, o3: null,
    trafficFactor: null, industryFactor: null, activity: s.activity,
  };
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

/** Deterministic what-if. /api/simulation accepts ONLY temperature, windSpeed, precipitation. */
export async function runLocal(input: SimulationInput) {
  const body: SimulationRequest = {};
  if (input.temperature != null) body.temperature = input.temperature;
  if (input.windSpeed != null) body.windSpeed = input.windSpeed;
  if (input.precipitation != null) body.precipitation = input.precipitation;
  const v = state.version;
  commit({ ...state, local: { status: "loading", data: null, error: null }, cleared: false });
  let next: Async<SimulationResult>;
  try {
    const r = await apiPost<SimulationResult>("/api/simulation", body);
    next = { status: "ok", data: normalizeSimulation(r.data as SimulationResult), error: null, usedFallback: r.usedFallback };
  } catch (e) {
    next = { status: "error", data: null, error: msg(e) };
  }
  if (v === state.version) commit({ ...state, local: next }); // else: inputs changed meanwhile → drop
}

/** Sends ALL 13 current inputs (+ activity) to the proposed POST /api/simulation/analyze. */
export async function analyzeScenario(input: SimulationInput, baseline: Baseline) {
  const v = state.version;
  const req: SimulationAnalysisRequest = { contractVersion: CONTRACT_VERSION, language: "tr", input, baseline, localResult: state.local.data };
  commit({ ...state, analysis: { status: "loading", data: null, error: null }, cleared: false });
  let next: Async<SimulationAnalysisResponse>;
  try {
    const r = await apiPost<SimulationAnalysisResponse>("/api/simulation/analyze", req);
    next = { status: "ok", data: normalizeAnalysis(r.data as SimulationAnalysisResponse), error: null, usedFallback: r.usedFallback, req };
  } catch (e) {
    next = e instanceof ApiFailure && (e.status === 404 || e.status === 405)
      ? { status: "error", data: null, unavailable: true, error: "Yapay zekâ analiz uç noktası (POST /api/simulation/analyze) backend'de bulunamadı. Girdiler gönderilmeye hazır; sonuç üretilmedi." }
      : e instanceof ApiFailure && e.status === 422
        ? { status: "error", data: null, error: "Backend isteği reddetti (HTTP 422). Alan şeması uyumsuz olabilir: 13 değişkenli SimulationInput henüz backend'de kabul edilmiyor olabilir (docs/simulation-analyze-contract.md)." }
        : { status: "error", data: null, error: msg(e) };
  }
  if (v === state.version) commit({ ...state, analysis: next });
}
