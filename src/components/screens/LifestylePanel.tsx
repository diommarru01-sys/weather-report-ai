"use client";

import type { LifestyleCurrent } from "@/lib/contracts";
import { normalizeLifestyle } from "../api/normalize";
import { DataKindBadge, ErrorBox, FallbackBanner, Loading, formatTime } from "../Banners";
import { useLiveApi } from "../useLiveApi";
import { Alert, Card, SectionHeader } from "../ui";

const dash = "—";
const num = (v: number | null | undefined, unit: string) => (v == null ? dash : `${Math.round(v * 10) / 10} ${unit}`);

/**
 * "Günlük yaşam" — weather + clothing advice from GET /api/lifestyle/current.
 * `outdoorWarningTr` is deliberately NOT shown: it conflicts with the EEA health messages.
 */
export function LifestylePanel({ sample }: { sample: boolean }) {
  const st = useLiveApi<LifestyleCurrent>("/api/lifestyle/current", normalizeLifestyle);

  if (!st.available)
    return (
      <Card>
        <SectionHeader title="Günlük yaşam" />
        <Alert tone="amber" role="status" title="Canlı backend gerekli.">Kıyafet ve hava durumu özeti yalnızca canlı backend&apos;den gelir; örnek veri üretilmez.</Alert>
      </Card>
    );
  if (st.loading) return <Loading label="Günlük yaşam özeti alınıyor…" />;
  const d = st.response?.data;
  if (!d)
    return (
      <Card>
        <SectionHeader title="Günlük yaşam" />
        <ErrorBox onRetry={st.retry} hint="Örnek veri gösterilmez.">{st.error ?? "Günlük yaşam özeti alınamadı."}</ErrorBox>
      </Card>
    );

  const w = d.weather;
  const items: Array<[string, string, string]> = [
    ["Sıcaklık", num(w?.temperature, "°C"), "#34d399"],
    ["Hissedilen", num(w?.apparentTemperature, "°C"), "#22d3ee"],
    ["Rüzgâr", num(w?.windSpeed, "km/sa"), "#a78bfa"],
    ["Yağış", num(w?.precipitation, "mm"), "#60a5fa"],
  ];
  const main = d.provenance[d.provenance.length - 1];

  return (
    <Card>
      <SectionHeader
        title="Günlük yaşam"
        hint={w ? `Hava durumu · ${formatTime(w.time)}` : "Hava durumu verisi yok"}
        right={main ? <DataKindBadge isSample={sample} origin={main.origin} /> : undefined}
      />
      {st.response?.usedFallback && <div className="mb-3"><FallbackBanner /></div>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {items.map(([label, value, accent]) => (
          <div key={label} className="relative overflow-hidden rounded-xl border border-line bg-ink-800/70 p-3">
            <span className="absolute inset-x-0 top-0 h-0.5" style={{ background: accent }} aria-hidden />
            <p className="text-xs font-medium uppercase tracking-wider text-fg-mute">{label}</p>
            <p className="mt-1 text-xl font-bold tabular-nums text-fg">{value}</p>
          </div>
        ))}
      </div>
      <div className="mt-3">
        <p className="text-xs font-semibold uppercase tracking-widest text-neon">Ne giyilmeli?</p>
        {d.clothingTr.length ? (
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-fg">
            {d.clothingTr.map((c, i) => (<li key={i}>{c}</li>))}
          </ul>
        ) : (
          <p className="mt-1 text-sm text-fg-mute">Kıyafet önerisi üretilemedi (sıcaklık verisi yok).</p>
        )}
      </div>
      {d.notesTr.length > 0 && (
        <ul className="mt-3 list-disc space-y-0.5 pl-5 text-xs text-amber-signal">
          {d.notesTr.map((n, i) => (<li key={i}>{n}</li>))}
        </ul>
      )}
      <p className="mt-3 text-xs text-fg-mute">
        Meteorolojik model verisine dayalı genel öneridir; istasyon ölçümü değildir. Sağlık uyarıları için &ldquo;Sağlık&rdquo; sekmesine bakın.
      </p>
    </Card>
  );
}
