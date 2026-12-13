import type { EaqiCategoryId, OutdoorRating } from "@/lib/contracts";
import type { Tone } from "./ui";

export const RATING_STYLE: Record<OutdoorRating, { tone: Tone; color: string; labelTr: string }> = {
  suitable: { tone: "green", color: "#34d399", labelTr: "Uygun" },
  caution: { tone: "amber", color: "#fbbf24", labelTr: "Dikkatli" },
  unsuitable: { tone: "red", color: "#f87171", labelTr: "Uygun değil" },
  insufficient_data: { tone: "neutral", color: "#64748b", labelTr: "Veri yetersiz" },
};

const RANK: Partial<Record<OutdoorRating, number>> = { suitable: 0, caution: 1, unsuitable: 2 };

/**
 * Most restrictive rating the EEA general-population health messages can justify
 * for an air-quality category (source: airindex.eea.europa.eu, "Health messages"):
 *   good / fair / moderate → "usual outdoor activities" → suitable
 *   poor / very poor / extremely poor → "consider reducing intense activity if symptoms" → caution
 * Weather can lower a rating further, which the EEA air-quality messages do not cover.
 */
export function eeaBaseline(cat: EaqiCategoryId | null): OutdoorRating | null {
  if (!cat) return null;
  return cat === "good" || cat === "fair" || cat === "moderate" ? "suitable" : "caution";
}

/**
 * True when the backend rating is stricter than the EEA baseline AND the backend gave no
 * weather reason that could explain it (reasons hold only the "EAQI … — Kategori." line).
 */
export function conflictsWithEea(cat: EaqiCategoryId | null, rating: OutdoorRating, reasonsTr: string[]): boolean {
  const base = eeaBaseline(cat);
  if (!base || RANK[rating] === undefined) return false;
  if (reasonsTr.length > 1) return false; // weather-driven; not an air-quality conflict
  return RANK[rating]! > RANK[base]!;
}
