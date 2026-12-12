import { EAQI_CATEGORIES, type EaqiCategory } from "@/lib/contracts";

export function categoryForIndex(eaqi: number | null): EaqiCategory | null {
  if (eaqi == null) return null;
  return (
    EAQI_CATEGORIES.find((c) => eaqi >= c.min && (c.max === null || eaqi < c.max)) ??
    null
  );
}

/** Readable text colour on top of a category colour. */
export function textOn(hex: string): string {
  const n = parseInt(hex.slice(1), 16);
  const lum = 0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255);
  return lum > 150 ? "#111827" : "#ffffff";
}
