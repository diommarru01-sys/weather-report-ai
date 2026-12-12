"use client";

import { useState } from "react";
import { EAQI_CATEGORIES, type EaqiCategoryId, type RiskGroupId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { ErrorBox, Loading, SampleBanner } from "../Banners";
import { categoryForIndex, textOn } from "../eaqi";
import { Alert, Card, SectionHeader } from "../ui";

const ICON: Record<RiskGroupId, string> = { children: "🧒", elderly: "🧓", asthma: "🫁", heart_disease: "❤️" };

export function Screen4() {
  const health = useApi("/api/health-guidance");
  const air = useApi("/api/air/current");
  const [override, setOverride] = useState<EaqiCategoryId | null>(null);
  if (health.loading || air.loading) return <Loading />;
  const g = health.response?.data;
  if (!g) return <ErrorBox>{health.error ?? "Rehber alınamadı."}</ErrorBox>;

  const current = air.response?.data ? categoryForIndex(air.response.data.current.eaqi) : null;
  const selectedId: EaqiCategoryId = override ?? current?.id ?? "moderate";
  const selected = EAQI_CATEGORIES.find((c) => c.id === selectedId)!;

  return (
    <div className="space-y-5">
      {(health.isSample || air.isSample) && <SampleBanner />}
      <Alert tone="red" title="Tıbbi tavsiye değildir.">
        {g.disclaimerTr}
      </Alert>

      <Card glow>
        <SectionHeader
          title="Hava kalitesi kategorisi → genel bilgilendirme"
          hint={override ? "Seçtiğiniz kategori gösteriliyor." : `Güncel kategori: ${current?.labelTr ?? "bilinmiyor"}. Başka bir kategoriyi seçerek karşılaştırın.`}
        />
        <div role="group" aria-label="Hava kalitesi kategorisi seç" className="grid grid-cols-3 gap-2 sm:grid-cols-6">
          {EAQI_CATEGORIES.map((c) => {
            const on = c.id === selectedId;
            return (
              <button
                key={c.id}
                onClick={() => setOverride(c.id)}
                aria-pressed={on}
                className={`rounded-xl px-2 py-3 text-sm font-bold transition ${on ? "scale-105 ring-2 ring-white" : "opacity-60 hover:opacity-100"}`}
                style={{ background: c.color, color: textOn(c.color) }}
              >
                {c.labelTr}
                <span className="block text-[10px] font-medium opacity-80">
                  {c.min}–{c.max ?? "+"}
                </span>
              </button>
            );
          })}
        </div>
      </Card>

      <div className="grid gap-3 sm:grid-cols-2">
        {g.items.map((it) => (
          <article key={it.group} className="print-card relative overflow-hidden rounded-2xl border border-line bg-ink-850/80 p-5">
            <span className="absolute inset-x-0 top-0 h-1" style={{ background: selected.color }} aria-hidden />
            <h3 className="flex items-center gap-3 text-lg font-semibold">
              <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-ink-700 text-2xl" aria-hidden>
                {ICON[it.group]}
              </span>
              {it.labelTr}
              <span className="ml-auto rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ background: selected.color, color: textOn(selected.color) }}>
                {selected.labelTr}
              </span>
            </h3>
            <p className="mt-3 text-sm leading-relaxed text-fg-soft">{it.adviceByCategory[selectedId]}</p>
          </article>
        ))}
      </div>

      <Card>
        <SectionHeader title="Resmî kaynaklar" hint="Genel bilgilendirme bu kuruluşların rehberlerine dayanmalıdır" />
        <ul className="space-y-2">
          {g.references.map((r) => (
            <li key={r.url}>
              <a className="flex items-center justify-between gap-2 rounded-lg bg-ink-800/70 px-3 py-2 text-sm text-neon ring-1 ring-line hover:bg-ink-700" href={r.url} target="_blank" rel="noreferrer">
                {r.title}
                <span aria-hidden>↗</span>
              </a>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
