import type { AirHistory, AirPoint, AirQualityForecast, LifestyleCurrent, MunicipalReport, RegionComparison, ScenarioAssessment, OutdoorHours, PriorityList, SimulationAnalysisResponse, SimulationResult, SourceAnalysis } from "@/lib/contracts";
import type { CurrentAir } from "./types";

const HAS_OFFSET = /(Z|[+-]\d{2}:\d{2})$/;
/** Contract requires ISO timestamps WITH offset. Open-Meteo local times come without one. */
const withOffset = (t: string) => `${t}+03:00`;

export class InvalidShape extends Error {}

/**
 * Validate the minimum shape the Today screen needs and repair timestamps.
 * Throws InvalidShape (shown as a data error) rather than guessing missing structure.
 */
export function normalizeCurrentAir(raw: CurrentAir): CurrentAir {
  if (!raw || !raw.current || !Array.isArray(raw.last24h) || !Array.isArray(raw.provenance) || !raw.units || !raw.quality || !raw.location)
    throw new InvalidShape("Sunucudan gelen veri beklenen yapıda değil.");

  let repaired = false;
  const fix = (p: AirPoint): AirPoint => {
    if (HAS_OFFSET.test(p.time)) return p;
    repaired = true;
    return { ...p, time: withOffset(p.time) };
  };
  const current = fix(raw.current);
  const last24h = raw.last24h.map(fix);
  const quality = repaired
    ? { ...raw.quality, warnings: [...raw.quality.warnings, "Zaman damgalarında saat dilimi ofseti yoktu; Europe/Istanbul (+03:00) varsayıldı."] }
    : raw.quality;
  return { ...raw, current, last24h, quality };
}

const isArr = Array.isArray;
const bad = () => new InvalidShape("Sunucudan gelen veri beklenen yapıda değil.");

/** Forecast: validate shape and repair offset-less timestamps (never invents values). */
export function normalizeForecast(raw: AirQualityForecast): AirQualityForecast {
  if (!raw || !isArr(raw.hourly) || !isArr(raw.provenance) || !raw.quality || !raw.units) throw bad();
  const fix = <T extends { time: string }>(p: T): T => (HAS_OFFSET.test(p.time) ? p : { ...p, time: withOffset(p.time) });
  return { ...raw, hourly: raw.hourly.map((p) => ({ ...fix(p), weather: p.weather ? fix(p.weather) : null })) };
}

export function normalizeSources(raw: SourceAnalysis): SourceAnalysis {
  if (!raw || !isArr(raw.hypotheses) || !isArr(raw.provenance) || !raw.features || !raw.quality) throw bad();
  return raw;
}

export function normalizePriorities(raw: PriorityList): PriorityList {
  if (!raw || !isArr(raw.actions) || !isArr(raw.provenance)) throw bad();
  return raw;
}

export function normalizeReport(raw: MunicipalReport): MunicipalReport {
  if (!raw || !isArr(raw.sections) || (raw.generator !== "gemini" && raw.generator !== "template")) throw bad();
  return raw;
}

/* ── Yaşam / geçmiş / simülasyon uçları: yalnızca yapı doğrulanır, değer uydurulmaz ── */

export function normalizeLifestyle(raw: LifestyleCurrent): LifestyleCurrent {
  if (!raw || !isArr(raw.clothingTr) || !isArr(raw.provenance) || !isArr(raw.notesTr)) throw bad();
  return raw;
}

export function normalizeOutdoorHours(raw: OutdoorHours): OutdoorHours {
  if (!raw || !isArr(raw.hours) || !isArr(raw.provenance)) throw bad();
  const fix = (t: string) => (HAS_OFFSET.test(t) ? t : withOffset(t));
  return { ...raw, hours: raw.hours.map((h) => ({ ...h, time: fix(h.time), reasonsTr: isArr(h.reasonsTr) ? h.reasonsTr : [], weather: h.weather ?? { temperature: null, apparentTemperature: null, windSpeed: null, windDirection: null, precipitation: null } })) };
}

export function normalizeHistory(raw: AirHistory): AirHistory {
  if (!raw || !isArr(raw.hourly) || !isArr(raw.provenance) || !raw.quality || !raw.units) throw bad();
  return { ...raw, hourly: raw.hourly.map((p) => (HAS_OFFSET.test(p.time) ? p : { ...p, time: withOffset(p.time) })) };
}

export function normalizeSimulation(raw: SimulationResult): SimulationResult {
  if (!raw || !raw.effectiveWeather || !isArr(raw.clothingTr) || !isArr(raw.outdoorReasonsTr) || !isArr(raw.provenance)) throw bad();
  return raw;
}

export function normalizeAnalysis(raw: SimulationAnalysisResponse): SimulationAnalysisResponse {
  if (!raw || typeof raw.summaryTr !== "string" || !isArr(raw.impacts) || !isArr(raw.assumptionsTr) || !isArr(raw.uncertaintiesTr) || !isArr(raw.recommendationsTr) || !isArr(raw.provenance)) throw bad();
  return raw;
}

export function normalizeRegions(raw: RegionComparison): RegionComparison {
  if (!raw || !isArr(raw.regions) || raw.regions.some((r) => !r || typeof r.id !== "string")) throw bad();
  const fix = (t: string) => (HAS_OFFSET.test(t) ? t : withOffset(t));
  return {
    ...raw,
    regions: raw.regions.map((r) => ({ ...r, sameGridWith: isArr(r.sameGridWith) ? r.sameGridWith : [], provenance: isArr(r.provenance) ? r.provenance : [], current: r.current ? { ...r.current, time: fix(r.current.time) } : null })),
  };
}

export function normalizeScenario(raw: ScenarioAssessment): ScenarioAssessment {
  const i = raw?.scenarioIndicator;
  if (!raw || !i || typeof i.available !== "boolean" || typeof i.level !== "number" || typeof i.methodTr !== "string") throw bad();
  return raw;
}
