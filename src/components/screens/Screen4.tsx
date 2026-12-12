"use client";

import { useState } from "react";
import { EAQI_CATEGORIES, type EaqiCategoryId, type RiskGroupId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { SampleBanner } from "../Banners";
import { categoryForIndex, textOn } from "../eaqi";

const ICON: Record<RiskGroupId, string> = { children: "🧒", elderly: "🧓", asthma: "🫁", heart_disease: "❤️" };

export function Screen4() {
  const health = useApi("/api/health-guidance");
  const air = useApi("/api/air/current");
  const [override, setOverride] = useState<EaqiCategoryId | null>(null);
  if (health.loading || air.loading) return <p className="p-6 text-slate-500">Yükleniyor…</p>;
  const g = health.response?.data;
  if (!g)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {health.error ?? "Rehber alınamadı."}
      </p>
    );

  const current = air.response?.data ? categoryForIndex(air.response.data.current.eaqi) : null;
  const selectedId: EaqiCategoryId = override ?? current?.id ?? "moderate";
  const selected = EAQI_CATEGORIES.find((c) => c.id === selectedId)!;

  return (
    <div className="space-y-5">
      {(health.isSample || air.isSample) && <SampleBanner />}
      <div role="note" className="rounded-lg border-2 border-red-400 bg-red-50 p-3 text-sm text-red-950">
        <strong>Tıbbi tavsiye değildir.</strong> {g.disclaimerTr}
      </div>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="font-semibold">Hava kalitesi kategorisi</h2>
        <p className="text-xs text-slate-500">
          {override ? "Seçtiğiniz kategori gösteriliyor." : "Güncel kategori gösteriliyor."} Başka bir kategoriyi seçebilirsiniz.
        </p>
        <div className="mt-2 flex flex-wrap gap-2">
          {EAQI_CATEGORIES.map((c) => (
            <button
              key={c.id}
              onClick={() => setOverride(c.id)}
              aria-pressed={c.id === selectedId}
              className={`rounded-full px-3 py-1.5 text-sm font-medium ${c.id === selectedId ? "ring-2 ring-slate-900 ring-offset-2" : ""}`}
              style={{ background: c.color, color: textOn(c.color) }}
            >
              {c.labelTr}
            </button>
          ))}
        </div>
      </section>

      <div className="grid gap-3 sm:grid-cols-2">
        {g.items.map((it) => (
          <article key={it.group} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="flex items-center gap-2 font-semibold">
              <span className="text-2xl" aria-hidden>{ICON[it.group]}</span>
              {it.labelTr}
              <span className="ml-auto rounded-full px-2 py-0.5 text-xs font-semibold" style={{ background: selected.color, color: textOn(selected.color) }}>
                {selected.labelTr}
              </span>
            </h3>
            <p className="mt-2 text-sm text-slate-800">{it.adviceByCategory[selectedId]}</p>
          </article>
        ))}
      </div>

      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-1 font-semibold">Kaynaklar</h2>
        <ul className="list-disc pl-5 text-sm">
          {g.references.map((r) => (
            <li key={r.url}>
              <a className="text-sky-700 underline" href={r.url} target="_blank" rel="noreferrer">{r.title}</a>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
