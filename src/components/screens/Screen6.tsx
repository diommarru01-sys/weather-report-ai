"use client";

import { useState } from "react";
import type { AirQualitySnapshot, PriorityList, SourceAnalysis } from "@/lib/contracts";
import { useApi } from "../useApi";
import { SampleBanner, formatTime } from "../Banners";

function ReportBody({ req }: { req: { snapshot: AirQualitySnapshot; sources: SourceAnalysis; priorities: PriorityList } }) {
  const { response, loading, error, isSample } = useApi("/api/report", req);
  const [copied, setCopied] = useState(false);
  if (loading) return <p className="p-6 text-slate-500">Rapor hazırlanıyor…</p>;
  const r = response?.data;
  if (!r)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {error ?? "Rapor alınamadı."}
      </p>
    );

  const text = r.sections.map((s) => `${s.titleTr}\n${s.bodyTr}`).join("\n\n");
  const actions = req.priorities.actions;
  const immediate = actions.filter((a) => a.horizon === "immediate");
  const longTerm = actions.filter((a) => a.horizon === "long_term");

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <div className="flex flex-wrap items-center gap-2 text-sm print:hidden">
        <span className="rounded-full bg-slate-200 px-2 py-0.5 text-xs font-semibold">
          {r.generator === "gemini" ? "Yapay zekâ (Gemini) ile yazıldı" : "Şablon tabanlı rapor"}
        </span>
        <span className="text-slate-500">{formatTime(r.generatedAt)}</span>
        <button
          onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}
          className="ml-auto rounded-lg bg-white px-3 py-1.5 ring-1 ring-slate-300"
        >
          {copied ? "Kopyalandı" : "Kopyala"}
        </button>
        <button onClick={() => window.print()} className="rounded-lg bg-slate-900 px-3 py-1.5 text-white">
          Yazdır
        </button>
      </div>

      {!r.numbersVerified && (
        <div role="alert" className="rounded-lg border-2 border-red-500 bg-red-50 p-3 text-sm text-red-900">
          <strong>Uyarı:</strong> Rapordaki sayılar girdi verisiyle doğrulanamadı. Kullanmadan önce kontrol edin.
        </div>
      )}

      {r.sections.map((s) => (
        <section key={s.id} className="rounded-xl bg-white p-4 shadow-sm">
          <h2 className="mb-1 font-semibold">{s.titleTr}</h2>
          <p className="text-sm leading-relaxed text-slate-800">{s.bodyTr}</p>
          {s.id === "action_plan" && (
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <Plan title="Kısa vadeli (hemen uygulanabilir)" items={immediate.map((a) => a.titleTr)} />
              <Plan title="Uzun vadeli" items={longTerm.map((a) => a.titleTr)} />
            </div>
          )}
        </section>
      ))}
      <p className="text-xs text-slate-500">{r.disclaimerTr}</p>
    </div>
  );
}

function Plan({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="rounded-lg bg-slate-50 p-3">
      <h3 className="text-sm font-semibold">{title}</h3>
      {items.length === 0 ? (
        <p className="text-sm text-slate-500">Öneri yok.</p>
      ) : (
        <ol className="mt-1 list-decimal space-y-1 pl-5 text-sm">
          {items.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ol>
      )}
      <p className="mt-2 text-xs text-slate-500">Faydalar potansiyeldir, gerçekleşmiş sonuç değildir.</p>
    </div>
  );
}

export function Screen6() {
  const a = useApi("/api/air/current");
  const b = useApi("/api/analysis/sources");
  const c = useApi("/api/analysis/priorities");
  if (a.loading || b.loading || c.loading) return <p className="p-6 text-slate-500">Yükleniyor…</p>;
  const snapshot = a.response?.data,
    sources = b.response?.data,
    priorities = c.response?.data;
  if (!snapshot || !sources || !priorities)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {a.error ?? b.error ?? c.error ?? "Rapor için gerekli veriler alınamadı."}
      </p>
    );
  return <ReportBody req={{ snapshot, sources, priorities }} />;
}
