/**
 * NEFES AI — shared data contracts (v0.1)
 *
 * Single source of truth for types shared by backend, AI and frontend.
 * Types only: no runtime code, no dependencies. Changes go through a PR
 * that all three developers review.
 *
 * Scientific rules encoded here:
 *  - every dataset carries Provenance (measurement / model / forecast / fallback / simulation);
 *  - missing values are null, never 0 or an invented number;
 *  - source hypotheses are experimental explainable scores, NOT emission shares;
 *  - insufficient data => confidence "insufficient", no conclusion.
 */

export const CONTRACT_VERSION = "0.1.0" as const;

/* ───────────── Common ───────────── */

/**
 * ISO 8601 timestamp WITH explicit offset, e.g. "2026-01-15T08:00:00+03:00" (Europe/Istanbul, UTC+3, no DST).
 * Open-Meteo returns local times WITHOUT an offset when `timezone` is set; the backend must append the
 * offset (from the response's `utc_offset_seconds`) before data leaves the data layer.
 */
export type ISODateTime = string;

export interface Coordinates {
  lat: number;
  lon: number;
  /** Metres above sea level, if known. */
  elevationM?: number;
}

export type Pollutant = "pm2_5" | "pm10" | "no2" | "so2" | "co" | "o3";

/** Units as returned by Open-Meteo. Always carried with the data, never assumed. */
export interface Units {
  pm2_5: "μg/m³";
  pm10: "μg/m³";
  no2: "μg/m³";
  so2: "μg/m³";
  co: "μg/m³";
  o3: "μg/m³";
  temperature: "°C";
  windSpeed: "km/h" | "m/s";
  windDirection: "°";
  humidity: "%";
  pressure: "hPa";
  boundaryLayerHeight: "m";
  precipitation: "mm";
}

/* ───────────── Provenance & data quality ───────────── */

/**
 * measurement: real instrument reading at a station.
 * model: regional model analysis (e.g. CAMS via Open-Meteo, ~11 km grid) — NOT a street-scale measurement.
 * forecast: model prediction for the future.
 * fallback: clearly labelled backup data used when the API is unreachable.
 * simulation: scenario/what-if computation.
 */
export type DataOrigin = "measurement" | "model" | "forecast" | "fallback" | "simulation";

export interface Provenance {
  origin: DataOrigin;
  /** Human-readable provider, e.g. "Open-Meteo Air Quality API (CAMS Europe)". */
  source: string;
  /** Endpoint URL without secrets. */
  sourceUrl?: string;
  fetchedAt: ISODateTime;
  /** Model resolution in km if origin is model/forecast. */
  spatialResolutionKm?: number;
  /** Free-text caveat shown in the UI, e.g. "Regional model, not station data". */
  note?: string;
}

export interface DataQuality {
  /** 0–1 share of expected hourly values that are present. */
  completeness: number;
  expectedPoints: number;
  presentPoints: number;
  /** Pollutants / variables with gaps in the series. */
  missing: Array<Pollutant | "weather">;
  /** Values flagged as implausible (negative, absurdly large) and set to null. */
  invalidValuesDropped: number;
  warnings: string[];
}

/* ───────────── Air quality index (European AQI) ───────────── */

export type AqiStandard = "EU_AQI";

/**
 * Six European AQI categories, in order. Index bands checked against the Open-Meteo Air Quality API
 * documentation (european_aqi: 0-20, 20-40, 40-60, 60-80, 80-100, >100). Colours are the EEA palette;
 * Open-Meteo does not publish colours. Turkish labels are our own translation of the EEA names.
 */
export type EaqiCategoryId =
  | "good"
  | "fair"
  | "moderate"
  | "poor"
  | "very_poor"
  | "extremely_poor";

export interface EaqiCategory {
  id: EaqiCategoryId;
  /** Turkish label for UI. */
  labelTr: string;
  /** Inclusive lower bound, exclusive upper bound; last band has upper = null. */
  min: number;
  max: number | null;
  /** Hex colour used by gauge, hourly strip and map. */
  color: string;
}

/** Canonical table. Use this for every AQI colour/label so screens stay consistent. */
export const EAQI_CATEGORIES: readonly EaqiCategory[] = [
  { id: "good", labelTr: "İyi", min: 0, max: 20, color: "#50F0E6" },
  { id: "fair", labelTr: "Makul", min: 20, max: 40, color: "#50CCAA" },
  { id: "moderate", labelTr: "Orta", min: 40, max: 60, color: "#F0E641" },
  { id: "poor", labelTr: "Kötü", min: 60, max: 80, color: "#FF5050" },
  { id: "very_poor", labelTr: "Çok kötü", min: 80, max: 100, color: "#960032" },
  { id: "extremely_poor", labelTr: "Aşırı kötü", min: 100, max: null, color: "#7D2181" },
] as const;

/* ───────────── Stations ───────────── */

export interface Station {
  id: string;
  name: string;
  coordinates: Coordinates;
  /** "official" = national monitoring network, "model_grid" = Open-Meteo grid point (not a station). */
  kind: "official" | "other_network" | "model_grid";
  operator?: string;
  pollutants: Pollutant[];
  /** Latest reading if available. Null for model_grid points. */
  latest?: AirPoint | null;
  provenance: Provenance;
}

/* ───────────── Air quality & weather ───────────── */

export interface AirPoint {
  time: ISODateTime;
  pm2_5: number | null;
  pm10: number | null;
  no2: number | null;
  so2: number | null;
  co: number | null;
  o3: number | null;
  /** European AQI index value (Open-Meteo `european_aqi`). */
  eaqi: number | null;
}

export interface WeatherPoint {
  time: ISODateTime;
  temperature: number | null;
  windSpeed: number | null;
  /** Direction the wind comes FROM, degrees (0 = north). */
  windDirection: number | null;
  humidity: number | null;
  pressure: number | null;
  boundaryLayerHeight: number | null;
  precipitation: number | null;
}

/** Ekran 1 — GET /api/air/current */
export interface AirQualitySnapshot {
  contractVersion: typeof CONTRACT_VERSION;
  location: { name: string; coordinates: Coordinates };
  aqiStandard: AqiStandard;
  units: Units;
  current: AirPoint;
  currentCategory: EaqiCategoryId | null;
  /** Last 24 hours, oldest first. */
  last24h: AirPoint[];
  weather: WeatherPoint[];
  stations: Station[];
  quality: DataQuality;
  /** One provenance per dataset used (air, weather, stations). */
  provenance: Provenance[];
}

/* ───────────── Ekran 5 — Forecast ───────────── */

export interface ForecastPoint extends AirPoint {
  category: EaqiCategoryId | null;
  weather: WeatherPoint | null;
}

/** GET /api/air/forecast */
export interface AirQualityForecast {
  contractVersion: typeof CONTRACT_VERSION;
  location: { name: string; coordinates: Coordinates };
  aqiStandard: AqiStandard;
  units: Units;
  /** Next 24–48 hours, hourly, oldest first. */
  hourly: ForecastPoint[];
  /** Plain-language citizen summary. Generated from the numbers; must not add new numbers. */
  plainSummaryTr: string;
  quality: DataQuality;
  provenance: Provenance[];
}

/* ───────────── Ekran 2 — Source hypotheses ───────────── */

export type SourceId = "traffic" | "heating" | "industry" | "waste" | "unknown";

/** "insufficient" => the engine refuses to draw a conclusion. */
export type Confidence = "insufficient" | "low" | "medium" | "high";

/** A concrete, checkable data clue backing (or weakening) a hypothesis. */
export interface EvidenceItem {
  id: string;
  /** What was observed, e.g. "NO2 rises 07:00–09:00 on weekdays". */
  descriptionTr: string;
  /** Numbers computed by the engine; AI may only quote these. */
  metrics: Record<string, number | string | null>;
  direction: "supports" | "weakens";
  /** 0–1 weight inside the engine, not a probability. */
  strength: number;
}

/**
 * Experimental, explainable hypothesis score.
 * `score` is NOT an emission source share and must never be labelled as such in the UI.
 */
export interface SourceHypothesis {
  id: SourceId;
  labelTr: string;
  /** 0–1 relative plausibility score; null when confidence is "insufficient". */
  score: number | null;
  confidence: Confidence;
  evidence: EvidenceItem[];
  /** Other explanations that fit the same data. */
  alternativesTr: string[];
  /** Data that would raise or lower confidence. */
  missingDataTr: string[];
}

export interface TemporalFeatures {
  /** 24 values: mean per local hour per pollutant. */
  hourlyProfile: Record<Pollutant, Array<number | null>>;
  weekdayMean: Partial<Record<Pollutant, number | null>>;
  weekendMean: Partial<Record<Pollutant, number | null>>;
  /** Pearson correlation between pollutant and weather variable, null if undefined. */
  correlations: Array<{
    pollutant: Pollutant;
    variable: keyof Omit<WeatherPoint, "time">;
    r: number | null;
    n: number;
  }>;
  dominantWindDirection: number | null;
  sampleHours: number;
}

/** GET /api/analysis/sources */
export interface SourceAnalysis {
  contractVersion: typeof CONTRACT_VERSION;
  generatedAt: ISODateTime;
  /** Always shown with the chart. */
  disclaimerTr: string;
  /** True when the engine declined to conclude. */
  insufficientData: boolean;
  hypotheses: SourceHypothesis[];
  features: TemporalFeatures;
  quality: DataQuality;
  provenance: Provenance[];
}

/* ───────────── Analysis input (backend → AI engine) ───────────── */

/** Minimum hourly points for weekday/weekend and hourly-profile features. Below this => "insufficient". */
export const ANALYSIS_MIN_HOURS = 168 as const;
/** Recommended history window (days) the backend should request. */
export const ANALYSIS_WINDOW_DAYS = 14 as const;

/** One hour of merged air quality + weather, joined on `time`. */
export type AnalysisPoint = AirPoint & Omit<WeatherPoint, "time">;

/**
 * History series handed from the data layer to the analysis engine.
 * Backend exports `getAnalysisInput(): Promise<AnalysisInput>` from `src/lib/data`; the AI code calls this
 * function server-side (not over HTTP) and never fetches Open-Meteo itself.
 * Hours are contiguous and ascending; missing hours stay in the array with null values, so gaps are visible.
 * Past hours are origin "model" (air quality, CAMS) and "model"/reanalysis (weather); forecast hours are excluded.
 */
export interface AnalysisInput {
  contractVersion: typeof CONTRACT_VERSION;
  location: { name: string; coordinates: Coordinates };
  units: Units;
  windowStart: ISODateTime;
  windowEnd: ISODateTime;
  series: AnalysisPoint[];
  quality: DataQuality;
  provenance: Provenance[];
}

/* ───────────── Ekran 3 — Priorities ───────────── */

export interface PriorityAction {
  id: string;
  titleTr: string;
  relatedSource: SourceId;
  horizon: "immediate" | "long_term";
  /** Each 0–1; computed by the engine. */
  evidenceStrength: number;
  environmentalBenefitPotential: number;
  urgency: number;
  feasibility: number;
  /** Weighted result, 0–1. Weights are documented in the engine. */
  priorityScore: number;
  rationaleTr: string;
  /** Benefits are potential, never presented as achieved. */
  benefitNoteTr: string;
}

/** GET /api/analysis/priorities */
export interface PriorityList {
  contractVersion: typeof CONTRACT_VERSION;
  generatedAt: ISODateTime;
  /** Sorted by priorityScore descending. */
  actions: PriorityAction[];
  insufficientData: boolean;
  provenance: Provenance[];
}

/* ───────────── Ekran 4 — Health guidance ───────────── */

export type RiskGroupId = "children" | "elderly" | "asthma" | "heart_disease";

export interface HealthGuidanceItem {
  group: RiskGroupId;
  labelTr: string;
  /** Per EAQI category: general, non-personalised advice. */
  adviceByCategory: Record<EaqiCategoryId, string>;
}

/** GET /api/health-guidance — static, based on official guidance; not medical advice. */
export interface HealthGuidance {
  contractVersion: typeof CONTRACT_VERSION;
  items: HealthGuidanceItem[];
  /** Official guidance references (e.g. WHO, EEA, T.C. Sağlık Bakanlığı). */
  references: Array<{ title: string; url: string }>;
  disclaimerTr: string;
}

/* ───────────── Ekran 6 — Municipality report ───────────── */

export interface ReportSection {
  id:
    | "current_status"
    | "possible_sources"
    | "evidence"
    | "uncertainties"
    | "priority_actions"
    | "missing_data"
    | "action_plan";
  titleTr: string;
  bodyTr: string;
}

/** POST /api/report — body: ReportRequest */
export interface ReportRequest {
  snapshot: AirQualitySnapshot;
  sources: SourceAnalysis;
  priorities: PriorityList;
}

export interface MunicipalReport {
  contractVersion: typeof CONTRACT_VERSION;
  generatedAt: ISODateTime;
  sections: ReportSection[];
  /** "gemini" when the LLM wrote it, "template" for the offline fallback. */
  generator: "gemini" | "template";
  /** Numbers in the text that were checked against the input; false => show warning. */
  numbersVerified: boolean;
  disclaimerTr: string;
}

/* ───────────── API envelope ───────────── */

export interface ApiError {
  code: "UPSTREAM_UNAVAILABLE" | "INVALID_DATA" | "INSUFFICIENT_DATA" | "INTERNAL";
  messageTr: string;
}

/** Every endpoint returns this. `data` is null only when `error` is set. */
export interface ApiResponse<T> {
  ok: boolean;
  data: T | null;
  error: ApiError | null;
  /** True when `data` was built from fallback data. */
  usedFallback: boolean;
}

/* ═════════════════════════════════════════════════════════════════════════
 * Eklenen sözleşmeler (frontend, v0.1.0 ile uyumlu — mevcut tipler değişmedi)
 * Kaynak: feature/backend @97491e6 (api/lifestyle.py, models/lifestyle.py,
 * api/air_quality.py) ve gerçek JSON yanıtları. Backend'in döndürmediği alan yok.
 * contracts.ts şu an backend'de bu tipleri içermiyor → backend ekibine bildirildi.
 * ═════════════════════════════════════════════════════════════════════════ */

/** GET /api/lifestyle/outdoor-hours?activity= */
export type OutdoorActivity = "default" | "walking" | "running" | "cycling";
export type OutdoorRating = "suitable" | "caution" | "unsuitable" | "insufficient_data";

/** Hava durumu noktası; `apparentTemperature` lifestyle uçlarında vardır. */
export interface CurrentWeatherPoint extends WeatherPoint {
  apparentTemperature: number | null;
}

/** Saatlik kompakt hava durumu (outdoor-hours ve simulation). */
export interface HourWeatherCompact {
  temperature: number | null;
  apparentTemperature: number | null;
  windSpeed: number | null;
  windDirection: number | null;
  precipitation: number | null;
}

/** GET /api/lifestyle/current */
export interface LifestyleCurrent {
  contractVersion: string;
  generatedAt: ISODateTime;
  location: { name: string; coordinates: Coordinates };
  weather: CurrentWeatherPoint | null;
  airQuality: AirPoint | null;
  eaqiCategoryId: EaqiCategoryId | null;
  eaqiCategoryLabelTr: string | null;
  clothingTr: string[];
  /** Doğrulanmamış / EEA ile çelişen metin — arayüzde GÖSTERİLMEZ. */
  outdoorWarningTr: string | null;
  notesTr: string[];
  provenance: Provenance[];
}

export interface OutdoorHourPoint {
  time: ISODateTime;
  eaqi: number | null;
  categoryId: EaqiCategoryId | null;
  categoryLabelTr: string | null;
  rating: OutdoorRating;
  ratingTr: string;
  reasonsTr: string[];
  weather: HourWeatherCompact;
}

export interface OutdoorHours {
  contractVersion: string;
  generatedAt: ISODateTime;
  activity: OutdoorActivity;
  hours: OutdoorHourPoint[];
  suitableHours: ISODateTime[];
  unsuitableHours: ISODateTime[];
  hasSuitableHour: boolean;
  noneSuitableNoteTr: string | null;
  provenance: Provenance[];
}

/** POST /api/simulation — yalnızca değiştirilen alanlar gönderilir. */
export interface SimulationRequest {
  temperature?: number; // −60..60 °C
  windSpeed?: number; // 0..200 km/sa
  precipitation?: number; // 0..500 mm
  trafficFactor?: number; // 0..10 — backend yalnızca kaydeder, hesaplamaz (arayüzde kullanılmaz)
  industryFactor?: number; // 0..10 — idem
  /**
   * Backend @f5f1386: verilirse seçili ilçenin meteorolojik başlangıç verileri kullanılır; yoksa Karabük Merkez.
   * Kirletici alanları KABUL EDİLMEZ (extra="forbid" → 422); kirleticiler için POST /api/simulation/scenario kullanılır.
   */
  districtId?: DistrictId;
}

export interface SimulationResult {
  contractVersion: string;
  generatedAt: ISODateTime;
  baseDataTime: ISODateTime | null;
  baseDataNoteTr: string;
  effectiveWeather: HourWeatherCompact;
  clothingTr: string[];
  outdoorRating: OutdoorRating;
  outdoorRatingTr: string;
  outdoorReasonsTr: string[];
  /** Backend bugün her zaman null döndürür: kirlilik senaryosu hesaplanmaz. */
  pollutionScenario: null;
  pollutionScenarioNoteTr: string;
  provenance: Provenance[];
}

/** GET /api/air/history?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD */
export interface AirHistory {
  contractVersion: string;
  location: { name: string; coordinates: Coordinates };
  aqiStandard: AqiStandard;
  startDate: string;
  endDate: string;
  units: Units;
  hourly: AirPoint[];
  quality: DataQuality;
  provenance: Provenance[];
}

/* ═════════════════════════════════════════════════════════════════════════
 * ÖNERİLEN sözleşme — POST /api/simulation/analyze (GPT destekli senaryo analizi)
 * DURUM: Backend'de HENÜZ YOK. Frontend yalnızca bu şekle hazırlıklıdır; endpoint
 * yoksa arayüz "bağlı değil" der ve sahte sonuç üretmez. Ayrıntı: docs/simulation-analyze-contract.md
 * ═════════════════════════════════════════════════════════════════════════ */

/**
 * Kullanıcının 13 manuel senaryo girdisi + etkinlik türü (POST /api/simulation/analyze).
 * Alan adları mevcut sözleşmeyle aynıdır: hava durumu → WeatherPoint (temperature, humidity,
 * windSpeed, windDirection, precipitation), kirleticiler → AirPoint (pm2_5, pm10, no2, so2, co, o3),
 * katsayılar → SimulationRequest (trafficFactor, industryFactor).
 * Anahtarların HEPSİ her istekte bulunur; `null` = kullanıcı değiştirmedi (canlı değer kullanılır).
 * NOT: /api/simulation (SimulationRequest) yalnızca temperature/windSpeed/precipitation kabul eder;
 * bu tip ondan AYRIDIR.
 */
export interface SimulationInput {
  // meteoroloji
  temperature: number | null; // °C, −60..60
  humidity: number | null; // %, 0..100
  windSpeed: number | null; // km/sa, 0..200
  windDirection: number | null; // ° (rüzgârın GELDİĞİ yön), 0..360
  precipitation: number | null; // mm, 0..500
  // kirleticiler (µg/m³) — kullanıcı varsayımı; ölçüm/tahmin DEĞİL
  pm2_5: number | null; // 0..1000
  pm10: number | null; // 0..2000
  no2: number | null; // 0..2000
  so2: number | null; // 0..2000
  co: number | null; // 0..50000
  o3: number | null; // 0..1000
  // kullanıcı varsayımı (0..10); ölçüm/tahmin DEĞİL, kirliliği hesaplamaz
  trafficFactor: number | null;
  industryFactor: number | null;
  activity: OutdoorActivity; // zorunlu
}

export interface SimulationAnalysisRequest {
  contractVersion: string;
  language: "tr";
  /** Hedef ilçe (backend @f5f1386 doğrular: kimlik + koordinatlar güvenilir ilçe listesiyle ±0.01° eşleşmeli → aksi 422). */
  district: { id: DistrictId; nameTr: string; coordinates: { lat: number; lon: number }; sameGridWith: string[] };
  input: SimulationInput;
  /** Senaryonun dayandığı gerçek (model) veri; GPT'nin sayı uydurmaması için gönderilir. */
  baseline: {
    dataTime: ISODateTime | null;
    weather: HourWeatherCompact | null;
    humidity: number | null;
    /** Canlı model kirletici değerleri (µg/m³); yoksa null. */
    pollutants: Record<Pollutant, number | null> | null;
    eaqi: number | null;
    eaqiCategoryId: EaqiCategoryId | null;
  };
  /** Backend'in /api/simulation ile hesapladığı deterministik sonuç (varsa; yalnızca 3 hava alanını yansıtır). */
  localResult: SimulationResult | null;
}

export interface SimulationImpact {
  topic: "clothing" | "outdoor" | "air_quality" | "health" | "other";
  textTr: string;
  confidence: Confidence;
}

export interface SimulationAnalysisResponse {
  contractVersion: string;
  generatedAt: ISODateTime;
  inputEcho: SimulationInput;
  /** Backend'in doğruladığı ilçe; farklıysa arayüz yanıtı göstermez. */
  district?: { id: DistrictId; nameTr: string };
  generator: { provider: "openai"; model: string };
  summaryTr: string;
  impacts: SimulationImpact[];
  assumptionsTr: string[];
  uncertaintiesTr: string[];
  recommendationsTr: string[];
  /** Metindeki sayıların girdiyle doğrulandığı; false ise arayüz uyarı gösterir. */
  numbersVerified: boolean;
  disclaimerTr: string;
  /** Deterministik senaryo değerlendirmesi (GPT'den bağımsız); bkz. ScenarioAssessment. */
  scenarioEaqi?: number | null;
  scenarioEaqiCategoryId?: EaqiCategoryId | null;
  scenarioEaqiMethodTr?: string;
  scenarioIndicator?: ScenarioIndicator | null;
  provenance: Provenance[];
}

/* ═════════════════════════════════════════════════════════════════════════
 * GET /api/regions/compare — backend'de MEVCUT (feature/backend models/lifestyle.py).
 * contracts.ts'e eklendi; backend'in döndürdüğü alanların birebir karşılığı.
 * ═════════════════════════════════════════════════════════════════════════ */
export type DistrictId = "karabuk-merkez" | "safranbolu" | "yenice" | "eskipazar" | "eflani" | "ovacik";

export interface RegionData {
  id: DistrictId;
  nameTr: string;
  coordinates: Coordinates;
  dataAvailable: boolean;
  current: AirPoint | null;
  eaqiCategoryId: EaqiCategoryId | null;
  eaqiCategoryLabelTr: string | null;
  /** Backend'in bölge meteoroloji özeti; `humidity` backend @f5f1386 ile eklendi (yoksa null). */
  weather: (HourWeatherCompact & { humidity: number | null }) | null;
  /** Aynı Open-Meteo model hücresini paylaşan diğer ilçelerin adları. */
  sameGridWith: string[];
  provenance: Provenance[];
}

export interface RegionComparison {
  contractVersion: string;
  generatedAt: ISODateTime;
  regions: RegionData[];
  noteTr: string;
  provenance: Provenance[];
}

/* ═════════════════════════════════════════════════════════════════════════
 * POST /api/simulation/scenario — backend @f5f1386 (models/scenario_assessment.py, models/simulation_analysis.py).
 * GPT'den bağımsız, deterministik senaryo değerlendirmesi.
 * ═════════════════════════════════════════════════════════════════════════ */

/** Deneysel senaryo göstergesi — GERÇEK EAQI DEĞİLDİR (`isEaqi` her zaman false). */
export interface ScenarioIndicator {
  available: boolean;
  /** 0–5 deneysel seviye; EAQI kategorisi değildir. */
  level: number;
  /** Deneysel seviye adı ("… (deneysel)"); EAQI kategori adlarından bilerek farklıdır. */
  levelTr: string;
  /** 0–100 ölçeğinde bant alt sınırı (0/20/40/60/80/100); EAQI değeri DEĞİLDİR. */
  value: number | null;
  worstPollutant: Pollutant | null;
  /** Kirletici bazında deneysel seviye (0–5); yalnızca verisi olan kirleticiler. */
  pollutantLevels: Partial<Record<Pollutant, number>>;
  methodTr: string;
  isEaqi: false;
}

export interface ScenarioAssessmentRequest {
  contractVersion: string;
  language: "tr";
  input: SimulationInput;
  /** district ve localResult GEREKMEZ (backend extra="forbid"). */
  baseline: SimulationAnalysisRequest["baseline"];
}

export interface ScenarioAssessment {
  contractVersion: string;
  generatedAt: ISODateTime;
  inputEcho: SimulationInput;
  /**
   * Doğrulanmış senaryo EAQI'sı. Backend yalnızca kirletici DEĞİŞTİRİLMEDİYSE (canlı model EAQI'si) doldurur;
   * manuel kirletici varken null (tek saatlik değerler standart ortalama sürelerinin yerine geçemez).
   */
  scenarioEaqi: number | null;
  scenarioEaqiCategoryId: EaqiCategoryId | null;
  scenarioEaqiMethodTr: string;
  scenarioIndicator: ScenarioIndicator;
  provenance: Provenance[];
}
