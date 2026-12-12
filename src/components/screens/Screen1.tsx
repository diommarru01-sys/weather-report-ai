"use client";

import dynamic from "next/dynamic";
import { useApi } from "../useApi";
import { FallbackBanner, ProvenanceList, SampleBanner, formatTime } from "../Banners";
import { AqiGauge } from "./AqiGauge";
import { PollutantCards } from "./PollutantCards";
import { Last24hChart } from "./Last24hChart";

// Leaflet touches `window`, so it must not render on the server.
const MapView = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => <div className="h-80 animate-pulse rounded-xl bg-slate-200" />,
});

export function Screen1() {
  const { response, loading, error, isSample } = useApi("/api/air/current");

  if (loading) return <p className="p-6 text-slate-500">Yükleniyor…</p>;
  const d = response?.data;
  if (!d)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {error ?? "Veri alınamadı."}
      </p>
    );

  const hasModelGridOnly = d.stations.every((s) => s.kind === "model_grid");
  const lastWeather = d.weather[d.weather.length - 1] ?? null;

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      {response?.usedFallback && !isSample && <FallbackBanner />}

      <AqiGauge eaqi={d.current.eaqi} />
      <p className="text-xs text-slate-600">
        İndeks standardı: <strong>EU AQI</strong> (Avrupa Çevre Ajansı). Güncel değer zamanı:{" "}
        {formatTime(d.current.time)}.
      </p>

      <PollutantCards current={d.current} units={d.units} />

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-1 font-semibold">Ölçüm noktası ve rüzgâr yönü</h2>
        {hasModelGridOnly && (
          <p className="mb-2 text-xs text-amber-800">
            Gösterilen nokta resmî bir ölçüm istasyonu değil, bölgesel model ızgara noktasıdır.
          </p>
        )}
        <MapView stations={d.stations} wind={lastWeather} center={d.location.coordinates} />
        <p className="mt-1 text-xs text-slate-500">Ok, rüzgârın esme yönünü gösterir.</p>
      </section>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Son 24 saat</h2>
        <Last24hChart points={d.last24h} />
        {d.quality.completeness < 1 && (
          <p className="mt-1 text-xs text-amber-800">
            Eksik veri: {Math.round((1 - d.quality.completeness) * 100)}% — boşluklar çizgide kesinti olarak
            gösterilir.
          </p>
        )}
      </section>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Veri kaynağı</h2>
        <ProvenanceList items={d.provenance} />
        {d.quality.warnings.length > 0 && (
          <ul className="mt-2 list-disc pl-5 text-xs text-amber-800">
            {d.quality.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
