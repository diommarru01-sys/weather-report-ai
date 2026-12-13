"use client";

import { EAQI_CATEGORIES, type DistrictId, type RegionComparison, type RegionData } from "@/lib/contracts";
import { normalizeRegions } from "./api/normalize";
import { categoryForIndex } from "./eaqi";
import { useLiveApi } from "./useLiveApi";

/** The six districts of Karabük, in display order (ids match /api/regions/compare and the GeoJSON). */
export const DISTRICTS: ReadonlyArray<{ id: DistrictId; nameTr: string }> = [
  { id: "karabuk-merkez", nameTr: "Karabük Merkez" },
  { id: "safranbolu", nameTr: "Safranbolu" },
  { id: "yenice", nameTr: "Yenice" },
  { id: "eskipazar", nameTr: "Eskipazar" },
  { id: "eflani", nameTr: "Eflani" },
  { id: "ovacik", nameTr: "Ovacık" },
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
