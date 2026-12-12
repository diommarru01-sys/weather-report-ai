import type { AirQualitySnapshot, EaqiCategoryId, Station, WeatherPoint } from "@/lib/contracts";

/**
 * What GET /api/air/current actually returns today: a PARTIAL AirQualitySnapshot.
 * The backend does not yet send weather, stations or currentCategory, so the UI
 * treats them as optional and never invents them.
 */
export type CurrentAir = Omit<AirQualitySnapshot, "weather" | "stations" | "currentCategory"> & {
  weather?: WeatherPoint[];
  stations?: Station[];
  currentCategory?: EaqiCategoryId | null;
};
