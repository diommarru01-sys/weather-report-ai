"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { Confidence, SourceHypothesis, SourceId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { ProvenanceList, SampleBanner } from "../Banners";

const COLORS: Record<SourceId, string> = {
  traffic: "#2563eb",
  heating: "#ea580c",
  industry: "#64748b",
  waste: "#65a30d",
  unknown: "#a78bfa",
};

export const CONFIDENCE: Record<Confidence, { label: string; cls: string }> = {
  high: { label: "Yüksek güven", cls: "bg-emerald-100 text-emerald-900" },
  medium: { label: "Orta güven", cls: "bg-sky-100 text-sky-900" },
  low: { label: "Düşük güven", cls: "bg-amber-100 text-amber-900" },
  insufficient: { label: "Yetersiz veri", cls: "bg-slate-200 text-slate-800" },
};

export function ConfidenceBadge({ c }: { c: Confidence }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${CONFIDENCE[c].cls}`}>
      {CONFIDENCE[c].label}
    </span>
  );
}

function HypothesisCard({ h }: { h: SourceHypothesis }) {
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <header className="flex flex-wrap items-center gap-2">
        <span className="inline-block h-3 w-3 rounded-full" style={{ background: COLORS[h.id] }} aria-hidden />
        <h3 className="font-semibold">{h.labelTr}</h3>
        <ConfidenceBadge c={h.confidence} />
        <span className="ml-auto text-sm text-slate-600">
          Hipotez skoru: <strong>{h.score == null ? "—" : h.score.toFixed(2)}</strong>
        </span>
      </header>

      {h.confidence === "insufficient" && (
        <p className="mt-2 text-sm text-slate-600">
          Yeterli veri yok; bu kaynak için sonuç üretilmedi.
        </p>
      )}

      {h.evidence.length > 0 && (
        <ol className="mt-3 space-y-2">
          {h.evidence.map((e, i) => (
            <li key={e.id} className="flex gap-2 rounded-lg bg-slate-50 p-2 text-sm">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-bold text-white">
                {i + 1}
              </span>
              <div>
                <p>
                  {e.descriptionTr}{" "}
                  <span className={`text-xs font-semibold ${e.direction === "supports" ? "text-emerald-700" : "text-red-700"}`}>
                    ({e.direction === "supports" ? "destekliyor" : "zayıflatıyor"})
                  </span>
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {Object.entries(e.metrics)
                    .map(([k, v]) => `${k}: ${v ?? "—"}`)
                    .join(" · ")}
                </p>
              </div>
            </li>
          ))}
        </ol>
      )}

      <Details title="Alternatif açıklamalar" items={h.alternativesTr} />
      <Details title="Eksik veriler" items={h.missingDataTr} />
    </article>
  );
}

function Details({ title, items }: { title: string; items: string[] }) {
  return (
    <details className="mt-2 text-sm">
      <summary className="cursor-pointer font-medium text-slate-700">
        {title} ({items.length})
      </summary>
      {items.length === 0 ? (
        <p className="mt-1 text-slate-500">Kayıt yok.</p>
      ) : (
        <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
          {items.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      )}
    </details>
  );
}

export function Screen2() {
  const { response, loading, error, isSample } = useApi("/api/analysis/sources");
  if (loading) return <p className="p-6 text-slate-500">Yükleniyor…</p>;
  const d = response?.data;
  if (!d)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {error ?? "Analiz alınamadı."}
      </p>
    );

  const scored = d.hypotheses.filter((h) => h.score != null);
  const ring = scored.map((h) => ({ id: h.id, name: h.labelTr, value: h.score as number }));

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <div role="note" className="rounded-lg border border-amber-400 bg-amber-50 p-3 text-sm text-amber-950">
        <strong>Bilimsel belirsizlik uyarısı:</strong> {d.disclaimerTr}
      </div>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="font-semibold">Hipotez skorları (deneysel)</h2>
        <p className="text-xs text-slate-500">Göreli olasılık skorları; gerçek kaynak katkısını göstermez.</p>
        {d.insufficientData || ring.length === 0 ? (
          <p className="mt-4 rounded-lg bg-slate-100 p-6 text-center font-semibold text-slate-700">
            Yeterli veri yok
          </p>
        ) : (
          <div className="flex flex-col items-center gap-4 sm:flex-row">
            <div className="h-64 w-full sm:w-1/2" role="img" aria-label="Hipotez skorları halka grafiği">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={ring} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="85%" paddingAngle={2} isAnimationActive={false}>
                    {ring.map((r) => (
                      <Cell key={r.id} fill={COLORS[r.id]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(v) => `skor ${Number(v).toFixed(2)}`} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="w-full space-y-2 text-sm sm:w-1/2">
              {d.hypotheses.map((h) => (
                <li key={h.id} className="flex items-center gap-2">
                  <span className="inline-block h-3 w-3 rounded-full" style={{ background: COLORS[h.id] }} aria-hidden />
                  <span className="font-medium">{h.labelTr}</span>
                  <span className="text-slate-600">
                    {h.score == null ? "skor yok" : h.score.toFixed(2)}
                  </span>
                  <ConfidenceBadge c={h.confidence} />
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="font-semibold">Kanıtlar ve belirsizlikler</h2>
        {d.hypotheses.map((h) => (
          <HypothesisCard key={h.id} h={h} />
        ))}
      </section>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Veri kaynağı</h2>
        <ProvenanceList items={d.provenance} />
        <p className="mt-2 text-xs text-slate-500">Analiz {d.features.sampleHours} saatlik veriye dayanıyor.</p>
      </section>
    </div>
  );
}
