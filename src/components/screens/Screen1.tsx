"use client";

import dynamic from "next/dynamic";
import type { EaqiCategoryId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { DataKindBadge, ErrorBox, FallbackBanner, Loading, ProvenanceList, SampleBanner, formatTime } from "../Banners";
import { categoryForIndex, textOn } from "../eaqi";
import { Alert, Badge, Card, Legend, MetricCard, SectionHeader } from "../ui";
import { AqiGauge } from "./AqiGauge";
import { PollutantCards } from "./PollutantCards";
import { Last24hChart } from "./Last24hChart";

// Leaflet touches `window`, so it must not render on the server.
const MapView = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => <div className="h-80 animate-pulse rounded-xl bg-ink-800 sm:h-96" />,
});

const SUMMARY: Record<EaqiCategoryId, string> = {
  good: "Hava kalitesi iyi; belirgin bir kirlilik işareti yok.",
  fair: "Hava kalitesi makul; çoğu kişi için sorun beklenmiyor.",
  moderate: "Hava kalitesi orta düzeyde; hassas gruplar dikkatli olmalı.",
  poor: "Hava kalitesi kötü; hassas gruplar için risk artıyor.",
  very_poor: "Hava kalitesi çok kötü; herkes için risk artıyor.",
  extremely_poor: "Hava kalitesi aşırı kötü; açık havada kalmak önerilmez.",
};

const compass = (deg: number | null) =>
  deg == null ? "—" : ["K", "KD", "D", "GD", "G", "GB", "B", "KB"][Math.round(deg / 45) % 8];

export function Screen1() {
  const { response, loading, error, isSample, retry } = useApi("/api/air/current");
  if (loading) return <Loading label="Karabük hava kalitesi verisi alınıyor…" />;
  const d = response?.data;
  if (!d)
    return (
      <ErrorBox
        onRetry={retry}
        hint={isSample ? undefined : "Backend'in çalıştığından ve NEXT_PUBLIC_API_BASE adresinin doğru olduğundan emin olun. Örnek veri gösterilmez."}
      >
        {error ?? "Veri alınamadı."}
      </ErrorBox>
    );

  const cat = categoryForIndex(d.current.eaqi);
  const color = cat?.color ?? "#475569";
  const stations = d.stations ?? [];
  const hasModelGridOnly = stations.every((s) => s.kind === "model_grid");
  const lastWeather = d.weather?.[d.weather.length - 1] ?? null;
  const noWeather = !lastWeather;
  const main = d.provenance[0];

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      {response?.usedFallback && !isSample && <FallbackBanner />}

      {/* HERO */}
      <Card glow className="relative overflow-hidden">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full opacity-25 blur-3xl" style={{ background: color }} aria-hidden />
        <div className="relative grid items-center gap-6 lg:grid-cols-[minmax(0,22rem)_1fr]">
          <div>
            <AqiGauge eaqi={d.current.eaqi} />
            <div className="mt-3 flex justify-center">
              <span className="rounded-full px-4 py-1 text-lg font-bold" style={{ background: color, color: textOn(color) }}>
                {cat?.labelTr ?? "Veri yok"}
              </span>
            </div>
          </div>
          <div className="space-y-4">
            <div>
              <p className="text-xs font-medium uppercase tracking-widest text-neon">Karabük · EU AQI</p>
              <p className="mt-1 text-xl font-semibold leading-snug sm:text-2xl">{cat ? SUMMARY[cat.id] : "Güncel indeks değeri yok."}</p>
              <p className="mt-1 text-xs text-fg-mute">İndeks standardı: EU AQI (Avrupa Çevre Ajansı). Değer zamanı: {formatTime(d.current.time)}.</p>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <MetricCard label="Rüzgâr" value={lastWeather?.windSpeed ?? "—"} unit={noWeather ? undefined : "km/sa"} sub={noWeather ? "Bu kaynakta rüzgâr verisi yok" : `${compass(lastWeather?.windDirection ?? null)} yönünden`} accent="#22d3ee" />
              <MetricCard label="Sıcaklık" value={lastWeather?.temperature ?? "—"} unit={noWeather ? undefined : "°C"} sub={noWeather ? "Bu kaynakta sıcaklık verisi yok" : undefined} accent="#34d399" />
              <MetricCard label="Veri tamlığı" value={`%${Math.round(d.quality.completeness * 100)}`} sub={d.quality.missing.length ? `Eksik: ${d.quality.missing.join(", ")}` : "Eksik yok"} accent="#fbbf24" />
              <MetricCard label="Kaynak türü" value={<span className="text-xl">{main || isSample ? <DataKindBadge isSample={isSample} origin={main?.origin} /> : "—"}</span>} sub={isSample ? "gerçek ölçüm veya model değil" : "bölgesel model, istasyon değil"} accent="#a78bfa" />
            </div>
          </div>
        </div>
      </Card>

      <PollutantCards current={d.current} units={d.units} />

      <Card>
        <SectionHeader title="Konum ve rüzgâr" hint="Karabük merkez noktası" right={<Badge tone="cyan">sembolik gösterim</Badge>} />
        {hasModelGridOnly && (
          <div className="mb-3">
            <Alert tone="amber">Gösterilen nokta resmî bir ölçüm istasyonu değil, bölgesel model ızgara noktasıdır.</Alert>
          </div>
        )}
        <MapView
          stations={stations}
          wind={lastWeather}
          center={d.location.coordinates}
          color={color}
          info={{
            eaqi: d.current.eaqi,
            categoryLabel: cat?.labelTr ?? "Veri yok",
            time: formatTime(d.current.time),
            source: main?.source ?? "—",
            kind: isSample ? "örnek (sentetik) veri" : main?.origin === "model" ? "bölgesel model verisi (istasyon ölçümü değil)" : (main?.origin ?? "—"),
          }}
        />
        <div className="mt-3 space-y-2">
          <Legend items={[{ color, label: "Sembolik çember: konum ve güncel AQI rengi", dashed: true }]} />
          <p className="text-xs text-fg-mute">
            Çember yalnızca noktayı işaretleyen <strong className="text-fg-soft">sembolik bir gösterimdir</strong>. Gerçek kirlilik yayılım sınırı, etki alanı veya istasyon
            kapsama alanı <strong className="text-fg-soft">değildir</strong>; yarıçapı bir mesafe ifade etmez. Ayrıntı için çembere tıklayın.{noWeather ? " Bu veri kaynağında rüzgâr bilgisi olmadığı için rüzgâr oku gösterilmiyor." : " Ok, rüzgârın esme yönünü gösterir."}
          </p>
        </div>
      </Card>

      <Card>
        <SectionHeader title="Son 24 saat" hint="Saatlik değerler; eksik saatler çizgide kesinti olarak görünür" />
        <Last24hChart points={d.last24h} />
        {d.quality.completeness < 1 && (
          <p className="mt-2 text-xs text-amber-signal">Eksik veri: %{Math.round((1 - d.quality.completeness) * 100)}</p>
        )}
      </Card>

      <Card>
        <SectionHeader title="Veri kaynağı" />
        <ProvenanceList items={d.provenance} sample={isSample} />
        {d.quality.warnings.length > 0 && (
          <ul className="mt-2 list-disc pl-5 text-xs text-amber-signal">
            {d.quality.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
