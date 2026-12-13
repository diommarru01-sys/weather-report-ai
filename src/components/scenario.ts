import { POLLUTANT_KEYS, type DistrictSim } from "./simulationStore";

import type { EaqiCategoryId, SimulationInput } from "@/lib/contracts";
import { categoryForIndex } from "./eaqi";

export type ScenarioView =
  | { state: "ready"; eaqi: number; categoryId: EaqiCategoryId; color: string; labelTr: string }
  | { state: "pending"; reason: "not_run" | "no_result" | "invalid" | "unsupported" };

/** True when the user changed at least one pollutant (a preset changes all of them): only then an AQI result is expected. */
export const aqiRelevant = (input: SimulationInput) => POLLUTANT_KEYS.some((k) => input[k] != null);

/**
 * What the map shows for a district's scenario. NEVER falls back to the live AQI:
 * a value is "ready" only if the backend returned scenarioEaqi AND its category matches the shared EU AQI table.
 * Returns null when no AQI result is expected (no pollutant was changed).
 */
export function scenarioView(d: DistrictSim, input: SimulationInput): ScenarioView | null {
  if (!aqiRelevant(input)) return null;
  const res = d.local.data;
  if (!res) return { state: "pending", reason: "not_run" };
  const v = res.scenarioEaqi;
  if (v == null) return { state: "pending", reason: d.local.unavailable ? "unsupported" : "no_result" };
  const cat = categoryForIndex(v);
  if (!Number.isFinite(v) || v < 0 || v > 500 || !cat || cat.id !== res.scenarioEaqiCategoryId) return { state: "pending", reason: "invalid" };
  return { state: "ready", eaqi: v, categoryId: cat.id, color: cat.color, labelTr: cat.labelTr };
}
