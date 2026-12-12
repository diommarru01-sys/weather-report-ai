"use client";

import type { PriorityAction, SourceId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { ProvenanceList, SampleBanner } from "../Banners";

const SOURCE: Record<SourceId, string> = {
  traffic: "Trafik", heating: "Isınma", industry: "Sanayi", waste: "Atık", unknown: "Belirsiz",
};

function Bar({ label, v }: { label: string; v: number }) {
  return (
    <div className="text-xs">
      <div className="flex justify-between">
        <span>{label}</span>
        <span className="font-semibold">{v.toFixed(2)}</span>
      </div>
      <div className="h-2 rounded-full bg-slate-200">
        <div className="h-2 rounded-full bg-slate-700" style={{ width: `${Math.round(v * 100)}%` }} />
      </div>
    </div>
  );
}

function ActionCard({ a, rank }: { a: PriorityAction; rank: number }) {
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <header className="flex items-start gap-3">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-sm font-bold text-white">
          {rank}
        </span>
        <div className="flex-1">
          <h3 className="font-semibold">{a.titleTr}</h3>
          <p className="text-xs text-slate-500">İlgili hipotez: {SOURCE[a.relatedSource]}</p>
        </div>
        <div className="text-right">
          <p className="text-xs text-slate-500">Öncelik puanı</p>
          <p className="text-xl font-bold">{a.priorityScore.toFixed(2)}</p>
        </div>
      </header>
      <p className="mt-3 text-sm text-slate-800">
        <strong>Gerekçe:</strong> {a.rationaleTr}
      </p>
      <div className="mt-3 grid grid-cols-2 gap-3">
        <Bar label="Kanıt gücü" v={a.evidenceStrength} />
        <Bar label="Çevresel fayda potansiyeli" v={a.environmentalBenefitPotential} />
        <Bar label="Aciliyet" v={a.urgency} />
        <Bar label="Uygulanabilirlik" v={a.feasibility} />
      </div>
      <p className="mt-2 text-xs text-slate-500">{a.benefitNoteTr}</p>
    </article>
  );
}

export function Screen3() {
  const { response, loading, error, isSample } = useApi("/api/analysis/priorities");
  if (loading) return <p className="p-6 text-slate-500">Yükleniyor…</p>;
  const d = response?.data;
  if (!d)
    return (
      <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-900">
        {error ?? "Öncelik listesi alınamadı."}
      </p>
    );
  if (d.insufficientData || d.actions.length === 0)
    return <p className="rounded-lg bg-slate-100 p-6 text-center font-semibold">Yeterli veri yok; öncelik sıralaması üretilmedi.</p>;

  const sorted = [...d.actions].sort((a, b) => b.priorityScore - a.priorityScore);
  const groups: Array<[string, PriorityAction["horizon"]]> = [
    ["Hemen uygulanabilir", "immediate"],
    ["Uzun vadeli", "long_term"],
  ];

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-950">
        Öncelikler deneysel hipotezlere dayanır. Faydalar <strong>potansiyeldir</strong>; gerçekleşmiş bir iyileşme değildir.
      </p>
      {groups.map(([title, horizon]) => {
        const list = sorted.filter((a) => a.horizon === horizon);
        return (
          <section key={horizon} className="space-y-3">
            <h2 className="font-semibold">{title}</h2>
            {list.length === 0 ? (
              <p className="text-sm text-slate-500">Bu grupta öneri yok.</p>
            ) : (
              list.map((a) => <ActionCard key={a.id} a={a} rank={sorted.indexOf(a) + 1} />)
            )}
          </section>
        );
      })}
      <section className="rounded-xl bg-white p-4 shadow-sm">
        <h2 className="mb-2 font-semibold">Veri kaynağı</h2>
        <ProvenanceList items={d.provenance} />
      </section>
    </div>
  );
}
