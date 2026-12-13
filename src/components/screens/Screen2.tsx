"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { Confidence, SourceHypothesis, SourceId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { ErrorBox, Loading, ProvenanceList, SampleBanner } from "../Banners";
import { ANALYSIS_MIN_HOURS } from "@/lib/contracts";
import { Alert, Badge, Card, ChartBox, SectionHeader, chartStyle, type Tone } from "../ui";

const COLORS: Record<SourceId, string> = {
  traffic: "#22d3ee",
  heating: "#fb923c",
  industry: "#94a3b8",
  waste: "#84cc16",
  unknown: "#a78bfa",
};

const CONFIDENCE: Record<Confidence, { label: string; tone: Tone }> = {
  high: { label: "Yüksek güven", tone: "green" },
  medium: { label: "Orta güven", tone: "cyan" },
  low: { label: "Düşük güven", tone: "amber" },
  insufficient: { label: "Yetersiz veri", tone: "neutral" },
};

export function ConfidenceBadge({ c }: { c: Confidence }) {
  return <Badge tone={CONFIDENCE[c].tone}>{CONFIDENCE[c].label}</Badge>;
}

function Layer({ title, items, tone }: { title: string; items: string[]; tone: string }) {
  return (
    <details className="group rounded-lg bg-ink-900/60 text-sm ring-1 ring-line">
      <summary className="flex cursor-pointer items-center justify-between px-3 py-2 font-medium text-fg-soft">
        <span>{title}</span>
        <span className={`rounded-full px-2 text-xs ${tone}`}>{items.length}</span>
      </summary>
      {items.length === 0 ? (
        <p className="px-3 pb-3 text-fg-mute">Kayıt yok.</p>
      ) : (
        <ul className="list-disc space-y-1 px-8 pb-3 text-fg-soft">
          {items.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      )}
    </details>
  );
}

function HypothesisCard({ h }: { h: SourceHypothesis }) {
  const pct = h.score == null ? 0 : Math.round(h.score * 100);
  return (
    <article className="print-card relative overflow-hidden rounded-2xl border border-line bg-ink-850/80 p-4 sm:p-5">
      <span className="absolute inset-y-0 left-0 w-1" style={{ background: COLORS[h.id] }} aria-hidden />
      <header className="flex flex-wrap items-center gap-2">
        <h3 className="text-lg font-semibold">{h.labelTr}</h3>
        <ConfidenceBadge c={h.confidence} />
        <div className="ml-auto text-right">
          <p className="text-[11px] uppercase tracking-wider text-fg-mute">Hipotez skoru</p>
          <p className="text-2xl font-bold tabular-nums">{h.score == null ? "—" : h.score.toFixed(2)}</p>
        </div>
      </header>
      <div className="mt-2 h-1.5 rounded-full bg-ink-700" aria-hidden>
        <div className="h-1.5 rounded-full" style={{ width: `${pct}%`, background: COLORS[h.id] }} />
      </div>

      {h.confidence === "insufficient" && (
        <p className="mt-3 rounded-lg bg-ink-800 p-3 text-sm text-fg-soft">Yeterli veri yok; bu kaynak için sonuç üretilmedi.</p>
      )}

      {h.evidence.length > 0 && (
        <div className="mt-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-fg-mute">Kanıtlar</p>
          <ol className="space-y-2">
            {h.evidence.map((e, i) => (
              <li key={e.id} className="flex gap-3 rounded-lg bg-ink-900/60 p-3 text-sm ring-1 ring-line">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-neon/15 text-xs font-bold text-neon ring-1 ring-neon/40">{i + 1}</span>
                <div>
                  <p className="text-fg">
                    {e.descriptionTr}{" "}
                    <Badge tone={e.direction === "supports" ? "green" : "red"}>{e.direction === "supports" ? "destekliyor" : "zayıflatıyor"}</Badge>
                  </p>
                  {Object.keys(e.metrics).length > 0 && (
                    <p className="mt-1 font-mono text-[11px] text-fg-mute">
                      {Object.entries(e.metrics).map(([k, v]) => `${k}: ${v ?? "—"}`).join("  ·  ")}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <Layer title="Alternatif açıklamalar" items={h.alternativesTr} tone="bg-violet-signal/15 text-violet-signal" />
        <Layer title="Eksik veriler" items={h.missingDataTr} tone="bg-amber-signal/15 text-amber-signal" />
      </div>
    </article>
  );
}

export function Screen2() {
  const { response, loading, error, isSample, retry } = useApi("/api/analysis/sources");
  if (loading) return <Loading />;
  const d = response?.data;
  if (!d) return <ErrorBox onRetry={retry} hint={isSample ? undefined : "Örnek veri gösterilmez."}>{error ?? "Analiz alınamadı."}</ErrorBox>;

  const sampleHours = d.features.sampleHours;
  const smallSample = sampleHours < ANALYSIS_MIN_HOURS;
  const scoreSum = d.hypotheses.reduce((a, h) => a + (h.score ?? 0), 0);
  const looksLikeShares = Math.abs(scoreSum - 1) < 0.02;
  const ring = d.hypotheses.filter((h) => h.score != null).map((h) => ({ id: h.id, name: h.labelTr, value: h.score as number }));

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <Alert tone="violet" title="Deneysel analiz · bilimsel belirsizlik uyarısı:">
        {d.disclaimerTr}
      </Alert>

      {smallSample && (
        <Alert tone="red" role="alert" title="Örneklem yetersiz:">
          Analiz yalnızca {sampleHours} saatlik veriye dayanıyor; güvenilir saatlik profil ve hafta içi/sonu karşılaştırması için en az {ANALYSIS_MIN_HOURS} saat (14 gün) gerekir. Sonuçlar kesin değil, yalnızca ön göstergedir.
        </Alert>
      )}
      {!d.insufficientData && looksLikeShares && (
        <Alert tone="amber" title="Dikkat:">
          Skorların toplamı 1,00&apos;a normalize edilmiş olduğu için pay gibi görünebilir. Bunlar emisyon kaynağı payı veya yüzdesi değildir; deneysel hipotez skorlarıdır.
        </Alert>
      )}
      <Card glow>
        <SectionHeader title="Hipotez skorları" hint="Deneysel, açıklanabilir skorlar — kaynak katkısı veya emisyon ölçümü değildir" right={<Badge tone="violet">deneysel</Badge>} />
        {d.insufficientData || ring.length === 0 ? (
          <p className="rounded-xl bg-ink-800 p-8 text-center text-lg font-semibold text-fg-soft">Yeterli veri yok</p>
        ) : (
          <div className="grid items-center gap-4 md:grid-cols-2">
            <ChartBox h="h-72" label="Hipotez skorları halka grafiği">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={ring} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="88%" paddingAngle={3} stroke="#081226" strokeWidth={3} isAnimationActive={false}>
                    {ring.map((r) => (
                      <Cell key={r.id} fill={COLORS[r.id]} />
                    ))}
                  </Pie>
                  <Tooltip {...chartStyle.tooltip} formatter={(v) => `skor ${Number(v).toFixed(2)}`} />
                </PieChart>
              </ResponsiveContainer>
            </ChartBox>
            <ul className="space-y-2">
              {d.hypotheses.map((h) => (
                <li key={h.id} className="flex items-center gap-3 rounded-lg bg-ink-800/70 px-3 py-2 ring-1 ring-line">
                  <span className="h-3 w-3 rounded-full" style={{ background: COLORS[h.id] }} aria-hidden />
                  <span className="font-medium">{h.labelTr}</span>
                  <span className="ml-auto font-mono text-sm text-fg-soft">{h.score == null ? "skor yok" : h.score.toFixed(2)}</span>
                  <ConfidenceBadge c={h.confidence} />
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      <section className="space-y-3">
        <SectionHeader title="Kanıt, alternatif ve eksik veri katmanları" />
        {d.hypotheses.map((h) => (
          <HypothesisCard key={h.id} h={h} />
        ))}
      </section>

      <Card>
        <SectionHeader title="Veri kaynağı" hint={`Analiz ${d.features.sampleHours} saatlik veriye dayanıyor`} />
        <ProvenanceList items={d.provenance} sample={isSample} />
      </Card>
    </div>
  );
}
