/**
 * Frontend-owned SYNTHETIC mock data (same types as contracts.ts).
 * Invented values for UI development only — never real measurements.
 * Replaced by the real API when NEXT_PUBLIC_API_MODE=live.
 */
import sample from "@/mocks/air-current.sample.json";
import type {
  AirPoint,
  AirQualitySnapshot,
  ApiResponse,
  WeatherPoint,
} from "@/lib/contracts";

const BASE = new Date("2026-01-15T08:00:00+03:00").getTime();
const iso = (ms: number) => {
  const d = new Date(ms + 3 * 3600_000);
  return d.toISOString().replace(/\.\d+Z$/, "+03:00");
};

function eaqiFrom(pm25: number, pm10: number, no2: number): number {
  // Rough synthetic index for demo only (not the official EEA computation).
  return Math.round(Math.max(pm25 / 0.5, pm10 / 0.8, no2 / 1.0));
}

function buildSeries(): { air: AirPoint[]; wx: WeatherPoint[] } {
  const air: AirPoint[] = [];
  const wx: WeatherPoint[] = [];
  for (let i = -23; i <= 0; i++) {
    const t = BASE + i * 3600_000;
    const h = (8 + i + 24) % 24;
    const rush = Math.exp(-((h - 8) ** 2) / 6) + Math.exp(-((h - 19) ** 2) / 8);
    const night = h >= 21 || h <= 5 ? 1 : 0;
    const pm25 = +(14 + 10 * night + 6 * rush + 1.5 * Math.sin(i)).toFixed(1);
    const pm10 = +(pm25 * 1.55).toFixed(1);
    const no2 = +(14 + 18 * rush).toFixed(1);
    // 3 hours with a gap on purpose: missing values stay null, never 0.
    const gap = i >= -14 && i <= -12;
    air.push({
      time: iso(t),
      pm2_5: gap ? null : pm25,
      pm10: gap ? null : pm10,
      no2: gap ? null : no2,
      so2: gap ? null : +(4 + 2 * night).toFixed(1),
      co: gap ? null : +(220 + 120 * rush + 60 * night).toFixed(0) as unknown as number,
      o3: null,
      eaqi: gap ? null : eaqiFrom(pm25, pm10, no2),
    });
    wx.push({
      time: iso(t),
      temperature: +(1.5 + 3 * Math.sin((h - 9) / 24 * 2 * Math.PI)).toFixed(1),
      windSpeed: +(5 + 2 * Math.cos(i / 4)).toFixed(1),
      windDirection: 250,
      humidity: 82,
      pressure: 1018,
      boundaryLayerHeight: night ? 120 : 380,
      precipitation: 0,
    });
  }
  return { air, wx };
}

export function mockAirCurrent(): ApiResponse<AirQualitySnapshot> {
  const base = sample as unknown as ApiResponse<AirQualitySnapshot>;
  const { air, wx } = buildSeries();
  const current = air[air.length - 1];
  return {
    ...base,
    data: {
      ...(base.data as AirQualitySnapshot),
      current,
      currentCategory: "moderate",
      last24h: air,
      weather: wx,
    },
  };
}
