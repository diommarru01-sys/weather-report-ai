"use client";

import { Area, CartesianGrid, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ForecastPoint } from "@/lib/contracts";
import { useApi } from "../useApi";
import { DataKindBadge, ErrorBox, Loading, ProvenanceList, SampleBanner } from "../Banners";
import { categoryForIndex, textOn } from "../eaqi";
import { displayUnit } from "../pollutantInfo";
import { OutdoorHoursCard } from "./OutdoorHoursCard";
import { Alert, Badge, Card, ChartBox, Legend, SectionHeader, chartStyle } from "../ui";

const fmt = (iso: string, o: Intl.DateTimeFormatOptions) => new Date(iso).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", ...o });
const hh = (iso: string) => fmt(iso, { hour: "2-digit", minute: "2-digit" });
const dayHour = (iso: string) => fmt(iso, { weekday: "short", hour: "2-digit", minute: "2-digit" });
const dayName = (iso: string) => fmt(iso, { weekday: "long", day: "numeric", month: "long" });

export function Screen5() {
  const { response, loading, error, isSample, retry } = useApi("/api/air/forecast");
  if (loading) return <Loading />;
  const d = response?.data;
  if (!d) return <ErrorBox onRetry={retry} hint={isSample ? undefined : "Örnek veri gösterilmez."}>{error ?? "Tahmin alınamadı."}</ErrorBox>;

  const valid = d.hourly.filter((p): p is ForecastPoint & { eaqi: number } => p.eaqi != null);
  const best = valid.length ? valid.reduce((a, b) => (b.eaqi < a.eaqi ? b : a)) : null;
  const worst = valid.length ? valid.reduce((a, b) => (b.eaqi > a.eaqi ? b : a)) : null;
  const data = d.hourly.map((p) => ({ saat: dayHour(p.time), "EU AQI": p.eaqi, "PM2.5": p.pm2_5, PM10: p.pm10 }));

  const weatherPoints = d.hourly.filter((p) => p.weather && (p.weather.temperature != null || p.weather.windSpeed != null));
  const wxData = d.hourly.map((p) => ({ saat: dayHour(p.time), "Sıcaklık (°C)": p.weather?.temperature ?? null, "Rüzgâr (km/sa)": p.weather?.windSpeed ?? null }));
  const categoryFilled = d.hourly.filter((p) => p.category == null && p.eaqi != null).length;
  const noEaqi = d.hourly.filter((p) => p.eaqi == null).length;

  // Group hours by calendar day for the strip.
  const days: Array<{ label: string; points: ForecastPoint[] }> = [];
  for (const p of d.hourly) {
    const label = dayName(p.time);
    const last = days[days.length - 1];
    if (last && last.label === label) last.points.push(p);
    else days.push({ label, points: [p] });
  }

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <Alert tone="violet" role="status" title="Tahmin, ölçüm değildir.">
        Bu ekran bir model tahminini gösterir; gerçekleşen değerler farklı olabilir.
      </Alert>

      <div className="grid gap-3 sm:grid-cols-2">
        {([["En iyi beklenen saat", best, "#34d399"], ["En kötü beklenen saat", worst, "#fb923c"]] as const).map(([t, p, accent]) => {
          const c = p ? categoryForIndex(p.eaqi) : null;
          return (
            <Card key={t} glow className="relative overflow-hidden">
              <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: accent }} aria-hidden />
              <p className="text-xs font-semibold uppercase tracking-widest" style={{ color: accent }}>{t}</p>
              {p ? (
                <>
                  <p className="mt-1 text-3xl font-black">{dayHour(p.time)}</p>
                  <p className="mt-1 flex items-center gap-2 text-sm text-fg-soft">
                    EU AQI <strong className="text-fg">{p.eaqi}</strong>
                    {c && <span className="rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ background: c.color, color: textOn(c.color) }}>{c.labelTr}</span>}
                  </p>
                </>
              ) : (
                <p className="mt-1 text-fg-mute">Veri yok</p>
              )}
            </Card>
          );
        })}
      </div>

      <Card>
        <SectionHeader title="Sade yorum" right={<Badge tone="neutral">yorum</Badge>} />
        <p className="text-sm leading-relaxed text-fg-soft">{d.plainSummaryTr}</p>
      </Card>

      <OutdoorHoursCard sample={isSample} />

      <Card>
        <SectionHeader title="Saatlik şerit" hint="EU AQI — renk ve kategori adı birlikte" right={<DataKindBadge isSample={isSample} origin="forecast" />} />
        <div className="space-y-4">
          {days.map((day) => (
            <div key={day.label}>
              <p className="mb-1.5 text-xs font-semibold capitalize text-fg-mute">{day.label}</p>
              <div className="overflow-x-auto pb-1">
                <ol className="flex min-w-max gap-1">
                  {day.points.map((p) => {
                    const c = categoryForIndex(p.eaqi);
                    const isBest = best?.time === p.time;
                    const isWorst = worst?.time === p.time;
                    return (
                      <li key={p.time} className="w-11 text-center" title={`${dayHour(p.time)} — ${c?.labelTr ?? "veri yok"}${p.weather?.temperature != null ? `, ${p.weather.temperature}°C` : ""}${p.weather?.windSpeed != null ? `, rüzgâr ${p.weather.windSpeed} km/sa` : ""}`}>
                        <div className={`rounded-lg py-2 text-sm font-bold ${isBest || isWorst ? "ring-2 ring-white" : ""}`} style={{ background: c?.color ?? "#243d69", color: c ? textOn(c.color) : "#b6c5e0" }}>
                          {p.eaqi ?? "—"}
                        </div>
                        <div className="mt-1 text-[10px] leading-tight text-fg-soft">{c?.labelTr ?? "Veri yok"}</div>
                        <div className="text-[10px] text-fg-mute">{hh(p.time)}</div>
                        {(isBest || isWorst) && <div className="text-[9px] font-bold text-fg">{isBest ? "en iyi" : "en kötü"}</div>}
                      </li>
                    );
                  })}
                </ol>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <SectionHeader title="Tahmin grafiği" hint="48 saat" />
        <ChartBox label="48 saatlik PM2.5, PM10 ve EU AQI tahmini" h="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
              <defs>
                <linearGradient id="aqiFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.35} />
                  <stop offset="100%" stopColor="#22d3ee" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke={chartStyle.grid} />
              <XAxis dataKey="saat" interval={11} tick={chartStyle.tick} minTickGap={24} stroke={chartStyle.grid} />
              <YAxis tick={chartStyle.tick} stroke={chartStyle.grid} width={40} />
              <Tooltip {...chartStyle.tooltip} />
              <ReferenceLine y={40} stroke="#fbbf24" strokeDasharray="4 4" label={{ value: "Orta eşiği (40)", fontSize: 10, fill: "#fbbf24", position: "insideTopLeft" }} />
              <Area dataKey="EU AQI" stroke="#22d3ee" strokeWidth={2.5} fill="url(#aqiFill)" dot={false} isAnimationActive={false} connectNulls={false} />
              <Line dataKey="PM2.5" stroke="#f87171" strokeWidth={2} strokeDasharray="6 3" dot={false} isAnimationActive={false} connectNulls={false} />
              <Line dataKey="PM10" stroke="#fb923c" strokeWidth={2} strokeDasharray="2 3" dot={false} isAnimationActive={false} connectNulls={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </ChartBox>
        <div className="mt-2 space-y-1">
          <Legend items={[{ color: "#22d3ee", label: "EU AQI (indeks)" }, { color: "#f87171", label: `PM2.5 (${displayUnit(d.units.pm2_5)})`, dashed: true }, { color: "#fb923c", label: `PM10 (${displayUnit(d.units.pm10)})`, dashed: true }]} />
        </div>
      </Card>

      <Card>
        <SectionHeader title="Meteoroloji tahmini" hint="Sıcaklık ve rüzgâr hızı (model tahmini)" right={<DataKindBadge isSample={isSample} origin="forecast" />} />
        {weatherPoints.length === 0 ? (
          <p className="rounded-xl bg-ink-800 p-4 text-sm text-fg-soft">Bu tahmin için meteoroloji verisi alınamadı (weather alanı boş).</p>
        ) : (
          <>
            <ChartBox label="Sıcaklık ve rüzgâr hızı tahmini" h="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={wxData} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chartStyle.grid} />
                  <XAxis dataKey="saat" interval={11} minTickGap={24} tick={chartStyle.tick} stroke={chartStyle.grid} />
                  <YAxis tick={chartStyle.tick} stroke={chartStyle.grid} width={40} />
                  <Tooltip {...chartStyle.tooltip} />
                  <Line dataKey="Sıcaklık (°C)" stroke="#34d399" strokeWidth={2.5} dot={false} isAnimationActive={false} connectNulls={false} />
                  <Line dataKey="Rüzgâr (km/sa)" stroke="#22d3ee" strokeWidth={2} strokeDasharray="6 3" dot={false} isAnimationActive={false} connectNulls={false} />
                </LineChart>
              </ResponsiveContainer>
            </ChartBox>
            <div className="mt-2">
              <Legend items={[{ color: "#34d399", label: "Sıcaklık (°C)" }, { color: "#22d3ee", label: "Rüzgâr hızı (km/sa)", dashed: true }]} />
            </div>
            {weatherPoints.length < d.hourly.length && (
              <p className="mt-2 text-xs text-amber-signal">{d.hourly.length - weatherPoints.length} saat için meteoroloji verisi yok; çizgide boşluk olarak görünür.</p>
            )}
          </>
        )}
      </Card>

      <Card>
        <SectionHeader title="Veri kaynağı ve belirsizlik" />
        <ProvenanceList items={d.provenance} sample={isSample} />
        <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-fg-soft">
          <li>Tahmin bölgesel bir modele dayanır (yaklaşık kilometre ölçekli); sokak veya mahalle ölçeğini yansıtmaz.</li>
          <li>Belirsizlik ileri saatlere doğru artar; yerel yanma kaynakları ve ani rüzgâr değişimleri modelde eksik kalabilir.</li>
          {categoryFilled > 0 && <li>{categoryFilled} saatin kategorisi backend&apos;den gelmedi; EU AQI değerinden ortak sözleşme tablosuna göre hesaplandı.</li>}
          {noEaqi > 0 && <li>{noEaqi} saat için EU AQI değeri yok; bu saatler “Veri yok” olarak gösteriliyor.</li>}
          {d.quality.warnings.map((w, i) => (
            <li key={i}>{w}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
