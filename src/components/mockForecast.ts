/**
 * SYNTHETIC mock forecast + health guidance (same types as contracts.ts).
 * Invented for UI development; NOT a real forecast, NOT official guidance text.
 */
import type {
  AirQualityForecast,
  ApiResponse,
  ForecastPoint,
  Units,
} from "@/lib/contracts";
import { CONTRACT_VERSION } from "@/lib/contracts";
import { categoryForIndex } from "./eaqi";

const START = new Date("2026-01-15T09:00:00+03:00").getTime();
const iso = (ms: number) =>
  new Date(ms + 3 * 3600_000).toISOString().replace(/\.\d+Z$/, "+03:00");

const units: Units = {
  pm2_5: "μg/m³", pm10: "μg/m³", no2: "μg/m³", so2: "μg/m³", co: "μg/m³", o3: "μg/m³",
  temperature: "°C", windSpeed: "km/h", windDirection: "°", humidity: "%",
  pressure: "hPa", boundaryLayerHeight: "m", precipitation: "mm",
};

export function mockForecast(): ApiResponse<AirQualityForecast> {
  const hourly: ForecastPoint[] = [];
  for (let i = 0; i < 48; i++) {
    const t = START + i * 3600_000;
    const h = (9 + i) % 24;
    const night = h >= 20 || h <= 5 ? 1 : 0;
    const rush = Math.exp(-((h - 8) ** 2) / 6) + Math.exp(-((h - 19) ** 2) / 8);
    const day2 = i >= 24 ? 1.5 : 0; // second day: stagnant air, worse in the evening
    const pm25 = +(12 + 12 * night * (1 + day2 / 2) + 5 * rush + 1.2 * Math.sin(i)).toFixed(1);
    const pm10 = +(pm25 * 1.5).toFixed(1);
    const no2 = +(12 + 16 * rush).toFixed(1);
    const eaqi = Math.round(Math.max(pm25 / 0.5, pm10 / 0.8, no2 / 1.0));
    hourly.push({
      time: iso(t),
      pm2_5: pm25, pm10, no2,
      so2: +(4 + 2 * night).toFixed(1),
      co: Math.round(220 + 100 * rush + 60 * night),
      o3: null,
      eaqi,
      category: categoryForIndex(eaqi)?.id ?? null,
      weather: null,
    });
  }
  return {
    ok: true,
    usedFallback: true,
    error: null,
    data: {
      contractVersion: CONTRACT_VERSION,
      location: { name: "Karabük", coordinates: { lat: 41.2, lon: 32.62 } },
      aqiStandard: "EU_AQI",
      units,
      hourly,
      plainSummaryTr:
        "Gündüz saatlerinde hava kalitesinin daha iyi, akşam ve gece saatlerinde daha kötü olması bekleniyor. Bu yorum örnek veriden üretilmiştir.",
      quality: { completeness: 1, expectedPoints: 48, presentPoints: 48, missing: ["o3"], invalidValuesDropped: 0, warnings: ["Örnek veri: gerçek tahmin değildir."] },
      provenance: [
        { origin: "fallback", source: "Frontend sentetik örnek", fetchedAt: "2026-01-15T08:05:00+03:00", note: "Uydurma tahmin; gerçek model çıktısı değildir." },
      ],
    },
  };
}
