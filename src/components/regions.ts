"use client";

import { EAQI_CATEGORIES, type DistrictId, type RegionComparison, type RegionData } from "@/lib/contracts";
import { normalizeRegions } from "./api/normalize";
import { categoryForIndex } from "./eaqi";
import { useLiveApi } from "./useLiveApi";

/** The six districts of Karabük, in display order (ids match /api/regions/compare and the GeoJSON). */
export const DISTRICTS: ReadonlyArray<{ id: DistrictId; nameTr: string; lat: number; lon: number }> = [
  // lat/lon: district-centre coordinates of the backend's trusted list (services/districts.py); POST /api/simulation/analyze validates them (±0.01°).
  { id: "karabuk-merkez", nameTr: "Karabük Merkez", lat: 41.20488, lon: 32.62768 },
  { id: "safranbolu", nameTr: "Safranbolu", lat: 41.25083, lon: 32.69417 },
  { id: "yenice", nameTr: "Yenice", lat: 41.19962, lon: 32.33133 },
  { id: "eskipazar", nameTr: "Eskipazar", lat: 40.94298, lon: 32.53091 },
  { id: "eflani", nameTr: "Eflani", lat: 41.42289, lon: 32.95761 },
  { id: "ovacik", nameTr: "Ovacık", lat: 41.07661, lon: 32.91994 },
];

export const NO_DATA_COLOR = "#64748b";

/** Shared EU AQI colour standard; grey when the backend has no value for the district. */
export function regionColor(r: RegionData | undefined): string {
  if (!r || !r.dataAvailable || r.current?.eaqi == null) return NO_DATA_COLOR;
  const byId = EAQI_CATEGORIES.find((c) => c.id === r.eaqiCategoryId);
  return (byId ?? categoryForIndex(r.current.eaqi))?.color ?? NO_DATA_COLOR;
}

export function useRegions() {
  const st = useLiveApi<RegionComparison>("/api/regions/compare", normalizeRegions);
  const byId: Partial<Record<DistrictId, RegionData>> = {};
  for (const r of st.response?.data?.regions ?? []) byId[r.id] = r;
  return { ...st, data: st.response?.data ?? null, byId };
}
