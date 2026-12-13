import type { DistrictSim } from "./simulationStore";
import { POLLUTANT_KEYS } from "./simulationStore";
import type { EaqiCategoryId, ScenarioAssessment, SimulationInput } from "@/lib/contracts";
import { categoryForIndex } from "./eaqi";

/**
 * Experimental scenario-indicator scale (levels 0–5). Deliberately NOT the EU AQI palette (indigo ramp, different names),
 * so a scenario value can never be mistaken for a live EAQI category. Names mirror the backend's EXPERIMENTAL_LEVELS_TR.
 */
export const EXPERIMENTAL_SCALE: ReadonlyArray<{ level: number; color: string; labelTr: string }> = [
  { level: 0, color: "#c7d2fe", labelTr: "en düşük (deneysel)" },
  { level: 1, color: "#a5b4fc", labelTr: "düşük (deneysel)" },
  { level: 2, color: "#818cf8", labelTr: "yükselmiş (deneysel)" },
  { level: 3, color: "#6366f1", labelTr: "yüksek (deneysel)" },
  { level: 4, color: "#4338ca", labelTr: "çok yüksek (deneysel)" },
  { level: 5, color: "#312e81", labelTr: "aşırı yüksek (deneysel)" },
];

export type ScenarioView =
  | { state: "eaqi"; eaqi: number; categoryId: EaqiCategoryId; color: string; labelTr: string }
  | { state: "indicator"; level: number; value: number | null; color: string; levelTr: string; worst: string | null }
  | { state: "loading" }
  | { state: "error"; message: string }
  | { state: "unavailable" };

/** True when the user changed at least one pollutant (a preset changes all of them): only then a scenario is requested. */
export const aqiRelevant = (input: SimulationInput) => POLLUTANT_KEYS.some((k) => input[k] != null);

/** Validates a backend assessment: a real EAQI needs a category that matches the shared table; the indicator must say isEaqi=false. */
export function viewOfAssessment(a: ScenarioAssessment): ScenarioView {
  const v = a.scenarioEaqi;
  if (v != null) {
    const cat = categoryForIndex(v);
    if (Number.isFinite(v) && v >= 0 && v <= 500 && cat && cat.id === a.scenarioEaqiCategoryId)
      return { state: "eaqi", eaqi: v, categoryId: cat.id, color: cat.color, labelTr: cat.labelTr };
    return { state: "error", message: "Backend'in döndürdüğü AQI değeri kategorisiyle tutarsız; gösterilmedi." };
  }
  const i = a.scenarioIndicator;
  if (i.available && i.isEaqi === false && Number.isInteger(i.level) && i.level >= 0 && i.level <= 5)
    return { state: "indicator", level: i.level, value: i.value, color: EXPERIMENTAL_SCALE[i.level].color, levelTr: i.levelTr || EXPERIMENTAL_SCALE[i.level].labelTr, worst: i.worstPollutant };
  return { state: "unavailable" };
}

/**
 * What the map shows for a district's scenario. NEVER falls back to the live AQI.
 * Returns null when no scenario is expected (no pollutant was changed): the district keeps its live colour/value.
 */
export function scenarioView(d: DistrictSim, input: SimulationInput): ScenarioView | null {
  if (!aqiRelevant(input)) return null;
  const sc = d.scenario;
  if (sc.status === "error") return { state: "error", message: sc.error ?? "Senaryo alınamadı." };
  if (sc.status === "ok" && sc.data) return viewOfAssessment(sc.data);
  return { state: "loading" };
}
