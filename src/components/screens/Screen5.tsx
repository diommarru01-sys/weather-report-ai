"use client";

import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ForecastPoint } from "@/lib/contracts";
import { useApi } from "../useApi";
import { OriginBadge, ProvenanceList, SampleBanner } from "../Banners";
import { categoryForIndex, textOn } from "../eaqi";

const fmt = (iso: string, o: Intl.DateTimeFormatOptions) =>
  new Date(iso).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", ...o });
const hh = (iso: string) => fmt(iso, { hour: "2-digit", minute: "2-digit" });
const dayHour = (iso: string) => fmt(iso, { weekday: "short", hour: "2-digit", minute: "2-digit" });

export function Screen5() {
  const { response, loading, error, isSample } = useApi("/api/air/forecast");
  if (loading) return <p className="p-6 text-slate-500">Yükleniyor…</p>;
  const d = response?.data;
  if (!d)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {error ?? "Tahmin alınamadı."}
      </p>
    );

  const valid = d.hourly.filter((p): p is ForecastPoint & { eaqi: number } => p.eaqi != null);
  const best = valid.length ? valid.reduce((a, b) => (b.eaqi < a.eaqi ? b : a)) : null;
  const worst = valid.length ? valid.reduce((a, b) => (b.eaqi > a.eaqi ? b : a)) : null;
  const data = d.hourly.map((p) => ({ saat: dayHour(p.time), "EU AQI": p.eaqi, "PM2.5": p.pm2_5, PM10: p.pm10 }));

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <p className="flex flex-wrap items-center gap-2 rounded-lg bg-indigo-50 p-3 text-sm text-indigo-950">
        <OriginBadge origin="forecast" /> Bu bir model tahminidir, ölçüm değildir; gerçekleşen değerler farklı olabilir.
      </p>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-1 font-semibold">Sade yorum</h2>
        <p className="text-sm text-slate-800">{d.plainSummaryTr}</p>
      </section>

      {best && worst && (
        <div className="grid gap-3 sm:grid-cols-2">
          {([["En iyi beklenen saat", best], ["En kötü beklenen saat", worst]] as const).map(([t, p]) => {
            const c = categoryForIndex(p.eaqi);
            return (
              <div key={t} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-sm text-slate-600">{t}</p>
                <p className="text-lg font-bold">{dayHour(p.time)}</p>
                <p className="text-sm">
                  EU AQI {p.eaqi}{" "}
                  {c && (
                    <span className="rounded-full px-2 py-0.5 text-xs font-semibold" style={{ background: c.color, color: textOn(c.color) }}>
                      {c.labelTr}
                    </span>
                  )}
                </p>
              </div>
            );
          })}
        </div>
      )}

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Saatlik şerit (EU AQI)</h2>
        <div className="overflow-x-auto">
          <ol className="flex min-w-max gap-1">
            {d.hourly.map((p) => {
              const c = categoryForIndex(p.eaqi);
              return (
                <li key={p.time} className="w-12 text-center" title={`${dayHour(p.time)} — ${c?.labelTr ?? "veri yok"}`}>
                  <div
                    className="rounded-md py-2 text-sm font-bold"
                    style={{ background: c?.color ?? "#e2e8f0", color: c ? textOn(c.color) : "#475569" }}
                  >
                    {p.eaqi ?? "—"}
                  </div>
                  <div className="mt-0.5 text-[10px] leading-tight text-slate-600">{c?.labelTr ?? "Veri yok"}</div>
                  <div className="text-[10px] text-slate-400">{hh(p.time)}</div>
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Tahmin grafiği</h2>
        <div className="h-72 w-full" role="img" aria-label="48 saatlik PM2.5, PM10 ve EU AQI tahmini">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="saat" interval={5} tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 12 }} width={40} />
              <Tooltip />
              <ReferenceLine y={40} stroke="#94a3b8" strokeDasharray="4 4" label={{ value: "AQI 40", fontSize: 10, fill: "#64748b" }} />
              <Line dataKey="EU AQI" stroke="#0f172a" strokeWidth={2} dot={false} isAnimationActive={false} connectNulls={false} />
              <Line dataKey="PM2.5" stroke="#dc2626" strokeWidth={2} strokeDasharray="6 3" dot={false} isAnimationActive={false} connectNulls={false} />
              <Line dataKey="PM10" stroke="#2563eb" strokeWidth={2} strokeDasharray="2 3" dot={false} isAnimationActive={false} connectNulls={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-1 text-xs text-slate-500">PM2.5 ve PM10: {d.units.pm2_5}. EU AQI birimsiz indekstir.</p>
      </section>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Veri kaynağı ve belirsizlik</h2>
        <ProvenanceList items={d.provenance} />
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-600">
          <li>Tahmin bölgesel bir modele dayanır (yaklaşık kilometre ölçekli); sokak veya mahalle ölçeğini yansıtmaz.</li>
          <li>Tahmin belirsizliği ileri saatlere doğru artar; yerel yanma kaynakları ve ani rüzgâr değişimleri modelde eksik kalabilir.</li>
          {d.quality.warnings.map((w, i) => (<li key={i}>{w}</li>))}
        </ul>
      </section>
    </div>
  );
}
