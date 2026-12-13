"use client";

import { useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { AirHistory, AirPoint } from "@/lib/contracts";
import { normalizeHistory } from "../api/normalize";
import { DataKindBadge, ErrorBox, FallbackBanner, Loading, ProvenanceList } from "../Banners";
import { HOUR_MS, istanbulDate, shiftDate } from "../istanbul";
import { useLiveApi } from "../useLiveApi";
import { Alert, Card, ChartBox, Chip, Legend, SectionHeader, chartStyle } from "../ui";
import { Last24hChart } from "./Last24hChart";

type Range = "24h" | "7d" | "14d";
const DAYS: Record<Exclude<Range, "24h">, number> = { "7d": 7, "14d": 14 };
const RANGE_ERR = "Geçersiz veya desteklenmeyen tarih aralığı";

const label = (ms: number) =>
  new Date(ms).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

const SERIES = [
  { key: "PM2.5", field: "pm2_5", color: "#f87171", dash: undefined },
  { key: "PM10", field: "pm10", color: "#fb923c", dash: "6 3" },
  { key: "NO₂", field: "no2", color: "#22d3ee", dash: "2 3" },
] as const;
const STATS = [...SERIES.map((s) => [s.key, s.field] as const), ["EU AQI", "eaqi"] as const];

/** Last24h (already in the shared snapshot) or 7/14-day history from GET /api/air/history. */
export function HistoryCard({ last24h, completeness, isSample }: { last24h: AirPoint[]; completeness: number; isSample: boolean }) {
  const [range, setRange] = useState<Range>("24h");
  return (
    <Card>
      <SectionHeader
        title={range === "24h" ? "Son 24 saat" : `Son ${DAYS[range]} gün`}
        hint="Saatlik değerler; eksik saatler çizgide kesinti olarak görünür, sıfır olarak gösterilmez"
        right={
          <div className="flex gap-2" role="group" aria-label="Zaman aralığı">
            {(["24h", "7d", "14d"] as const).map((r) => (
              <Chip key={r} active={range === r} onClick={() => setRange(r)}>
                {r === "24h" ? "24 saat" : r === "7d" ? "7 gün" : "14 gün"}
              </Chip>
            ))}
          </div>
        }
      />
      {range === "24h" ? (
        <>
          <Last24hChart points={last24h} />
          {completeness < 1 && <p className="mt-2 text-xs text-amber-signal">Eksik veri: %{Math.round((1 - completeness) * 100)}</p>}
        </>
      ) : (
        <LongRange key={range} days={DAYS[range]} sample={isSample} />
      )}
    </Card>
  );
}

function LongRange({ days, sample }: { days: number; sample: boolean }) {
  // Normally ends today (Istanbul); if the server's own date is behind and rejects it, retry once with yesterday.
  const [shift, setShift] = useState(0);
  const end = shiftDate(istanbulDate(), -shift);
  const start = shiftDate(end, -(days - 1));
  const url = `/api/air/history?start_date=${start}&end_date=${end}`;
  const st = useLiveApi<AirHistory>(url, normalizeHistory);

  if (!st.available)
    return <Alert tone="amber" role="status" title="Canlı backend gerekli.">Geçmiş serisi yalnızca canlı backend&apos;den gelir; örnek (sentetik) geçmiş verisi üretilmez.</Alert>;
  if (st.loading) return <Loading label="Geçmiş veri alınıyor…" />;
  if (!st.response?.data) {
    if (shift === 0 && st.error?.includes(RANGE_ERR)) {
      return (
        <ErrorBox onRetry={() => setShift(1)} hint="Bugünün tarihi sunucuda henüz kabul edilmemiş olabilir; dünü bitiş günü alarak tekrar denenebilir.">
          {st.error}
        </ErrorBox>
      );
    }
    return <ErrorBox onRetry={st.retry} hint="Örnek veri gösterilmez.">{st.error ?? "Geçmiş veri alınamadı."}</ErrorBox>;
  }
  return <Series data={st.response.data} usedFallback={st.response.usedFallback} sample={sample} shifted={shift > 0} />;
}

function Series({ data, usedFallback, sample, shifted }: { data: AirHistory; usedFallback: boolean; sample: boolean; shifted: boolean }) {
  const { rows, expected, byField, future } = useMemo(() => {
    // Reference "now" = when the backend fetched the data (keeps render pure).
    const fetched = new Date(data.provenance[0]?.fetchedAt ?? "").getTime();
    const now = Number.isFinite(fetched) ? fetched : new Date(`${data.endDate}T23:00:00+03:00`).getTime();
    const map = new Map<number, AirPoint>();
    let future = 0;
    for (const p of data.hourly) {
      const t = Math.floor(new Date(p.time).getTime() / HOUR_MS) * HOUR_MS;
      if (t > now) future++; // model returns the rest of today too: that is not history
      else map.set(t, p);
    }
    // Fixed hourly axis: hours the API did not return become gaps (null), never 0.
    const startMs = new Date(`${data.startDate}T00:00:00+03:00`).getTime();
    const endMs = Math.min(new Date(`${data.endDate}T23:00:00+03:00`).getTime(), Math.floor(now / HOUR_MS) * HOUR_MS);
    const rows: Array<Record<string, number | string | null>> = [];
    for (let t = startMs; t <= endMs; t += HOUR_MS) {
      const p = map.get(t);
      rows.push({ saat: label(t), "PM2.5": p?.pm2_5 ?? null, PM10: p?.pm10 ?? null, "NO₂": p?.no2 ?? null });
    }
    const byField = STATS.map(([name, field]) => {
      const vals = [...map.values()].map((p) => p[field]).filter((v): v is number => v != null);
      return { name, n: vals.length, min: vals.length ? Math.min(...vals) : null, max: vals.length ? Math.max(...vals) : null, mean: vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null };
    });
    return { rows, expected: rows.length, byField, future };
  }, [data]);

  const anyData = byField.some((f) => f.n > 0);
  const f1 = (v: number | null) => (v == null ? "—" : v.toFixed(1));

  return (
    <div className="space-y-3">
      {usedFallback && !sample && <FallbackBanner />}
      {shifted && <Alert tone="amber" role="status">Sunucu bugünün tarihini kabul etmedi; aralık dünle bitiyor ({data.startDate} – {data.endDate}).</Alert>}
      <p className="flex flex-wrap items-center gap-2 text-xs text-fg-mute">
        <DataKindBadge isSample={sample} origin={data.provenance[0]?.origin ?? "model"} />
        {data.startDate} – {data.endDate} · bölgesel model analizi, istasyon ölçümü değil
      </p>

      {!anyData ? (
        <Alert tone="amber" role="status" title="Bu aralık için veri yok.">Backend bu tarihler için kullanılabilir değer döndürmedi; grafik çizilmedi.</Alert>
      ) : (
        <>
          <ChartBox label={`Son ${expected} saatlik PM2.5, PM10 ve NO2 değerleri`}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rows} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartStyle.grid} />
                <XAxis dataKey="saat" interval="preserveStartEnd" minTickGap={56} tick={chartStyle.tick} stroke={chartStyle.grid} />
                <YAxis tick={chartStyle.tick} stroke={chartStyle.grid} width={44} />
                <Tooltip {...chartStyle.tooltip} />
                {SERIES.map((s) => (
                  <Line key={s.key} dataKey={s.key} stroke={s.color} strokeWidth={2} strokeDasharray={s.dash} dot={false} connectNulls={false} isAnimationActive={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </ChartBox>
          <Legend items={SERIES.map((s) => ({ color: s.color, label: `${s.key} (µg/m³)`, dashed: !!s.dash }))} />

          <div className="overflow-x-auto">
            <table className="w-full min-w-[22rem] text-left text-xs">
              <caption className="pb-1 text-left text-fg-mute">Özet (yalnızca mevcut değerlerden; eksikler hesaba katılmaz)</caption>
              <thead className="text-fg-mute">
                <tr><th className="py-1 pr-3">Gösterge</th><th className="pr-3">En düşük</th><th className="pr-3">Ortalama</th><th className="pr-3">En yüksek</th><th>Dolu saat</th></tr>
              </thead>
              <tbody className="text-fg-soft">
                {byField.map((f) => (
                  <tr key={f.name} className="border-t border-line">
                    <td className="py-1 pr-3 font-semibold text-fg">{f.name}</td>
                    <td className="pr-3 tabular-nums">{f1(f.min)}</td>
                    <td className="pr-3 tabular-nums">{f1(f.mean)}</td>
                    <td className="pr-3 tabular-nums">{f1(f.max)}</td>
                    <td className={f.n < expected ? "text-amber-signal" : ""}>{f.n}/{expected}{f.n === 0 ? " · veri yok" : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <ul className="list-disc space-y-1 pl-5 text-xs text-amber-signal">
        {data.quality.warnings.map((w, i) => (<li key={i}>{w}</li>))}
        {future > 0 && <li>Yanıttaki {future} gelecek saat geçmiş olarak gösterilmedi.</li>}
      </ul>
      <p className="text-xs text-fg-mute">Backend tamlık değeri: %{Math.round(data.quality.completeness * 100)} ({data.quality.presentPoints}/{data.quality.expectedPoints} değer). Eksik: {data.quality.missing.length ? data.quality.missing.join(", ") : "yok"}.</p>
      <ProvenanceList items={data.provenance} sample={sample} />
    </div>
  );
}
