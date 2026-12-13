"use client";

import type { PriorityAction, SourceId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { ErrorBox, Loading, ProvenanceList, SampleBanner } from "../Banners";
import { Alert, Badge, Card, SectionHeader } from "../ui";

const SOURCE: Record<SourceId, string> = { traffic: "Trafik", heating: "Isınma", industry: "Sanayi", waste: "Atık", unknown: "Belirsiz" };

function Bar({ label, v, color }: { label: string; v: number; color: string }) {
  return (
    <div className="text-xs">
      <div className="mb-1 flex justify-between text-fg-soft">
        <span>{label}</span>
        <span className="font-mono font-semibold text-fg">{v.toFixed(2)}</span>
      </div>
      <div className="h-1.5 rounded-full bg-ink-700">
        <div className="h-1.5 rounded-full" style={{ width: `${Math.round(v * 100)}%`, background: color }} />
      </div>
    </div>
  );
}

function ActionCard({ a, rank, hot }: { a: PriorityAction; rank: number; hot: boolean }) {
  const accent = hot ? "#34d399" : "#22d3ee";
  return (
    <article className="print-card relative overflow-hidden rounded-2xl border border-line bg-ink-850/80 p-4 sm:p-5">
      <span className="absolute inset-y-0 left-0 w-1" style={{ background: accent }} aria-hidden />
      <header className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-lg font-black text-ink-950" style={{ background: accent }}>
          {rank}
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold leading-snug">{a.titleTr}</h3>
          <div className="mt-1 flex flex-wrap gap-1.5">
            <Badge tone={hot ? "green" : "cyan"}>{hot ? "Hemen uygulanabilir" : "Uzun vadeli"}</Badge>
            <Badge>{SOURCE[a.relatedSource]} hipotezi</Badge>
          </div>
        </div>
        <div className="text-right">
          <p className="text-[11px] uppercase tracking-wider text-fg-mute">Öncelik puanı</p>
          <p className="text-3xl font-black tabular-nums" style={{ color: accent }}>{a.priorityScore.toFixed(2)}</p>
        </div>
      </header>
      <p className="mt-3 rounded-lg bg-ink-900/60 p-3 text-sm text-fg-soft ring-1 ring-line">
        <strong className="text-fg">Gerekçe:</strong> {a.rationaleTr}
      </p>
      <div className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 lg:grid-cols-4">
        <Bar label="Kanıt gücü" v={a.evidenceStrength} color="#a78bfa" />
        <Bar label="Fayda potansiyeli" v={a.environmentalBenefitPotential} color="#34d399" />
        <Bar label="Aciliyet" v={a.urgency} color="#fb923c" />
        <Bar label="Uygulanabilirlik" v={a.feasibility} color="#22d3ee" />
      </div>
      <p className="mt-3 text-xs text-fg-mute">{a.benefitNoteTr}</p>
    </article>
  );
}

export function Screen3() {
  const { response, loading, error, isSample, retry } = useApi("/api/analysis/priorities");
  if (loading) return <Loading />;
  const d = response?.data;
  if (!d) return <ErrorBox onRetry={retry} hint={isSample ? undefined : "Örnek veri gösterilmez."}>{error ?? "Öncelik listesi alınamadı."}</ErrorBox>;
  if (d.insufficientData || d.actions.length === 0)
    return <p className="rounded-xl bg-ink-800 p-8 text-center text-lg font-semibold text-fg-soft">Yeterli veri yok; öncelik sıralaması üretilmedi.</p>;

  const sorted = [...d.actions].sort((a, b) => b.priorityScore - a.priorityScore);
  const top = sorted[0];
  const groups: Array<[string, string, PriorityAction["horizon"]]> = [
    ["Hemen uygulanabilir", "Kısa sürede başlatılabilecek adımlar", "immediate"],
    ["Uzun vadeli", "Planlama ve yatırım gerektiren adımlar", "long_term"],
  ];

  return (
    <div className="space-y-5">
      {isSample && <SampleBanner />}
      <Card glow>
        <p className="text-xs font-semibold uppercase tracking-widest text-mint">Sistemin önerisi</p>
        <p className="mt-1 text-xl font-bold leading-snug sm:text-2xl">Önce: {top.titleTr}</p>
        <p className="mt-1 text-sm text-fg-soft">{sorted.length} müdahale; kanıt gücü, fayda potansiyeli, aciliyet ve uygulanabilirliğe göre sıralandı.</p>
      </Card>
      <Alert tone="amber">Öncelikler deneysel hipotezlere dayanır. Faydalar <strong>potansiyeldir</strong>; gerçekleşmiş bir iyileşme değildir.</Alert>
      {sorted.some((a) => a.rationaleTr.includes("%")) && (
        <Alert tone="violet">Gerekçe metinlerindeki yüzdeler deneysel hipotez ağırlıklarıdır; kaynakların emisyon payı veya gerçekleşmiş bir azalma değildir.</Alert>
      )}

      {groups.map(([title, hint, horizon]) => {
        const list = sorted.filter((a) => a.horizon === horizon);
        return (
          <section key={horizon} className="space-y-3">
            <SectionHeader title={title} hint={hint} />
            {list.length === 0 ? <p className="text-sm text-fg-mute">Bu grupta öneri yok.</p> : list.map((a) => <ActionCard key={a.id} a={a} rank={sorted.indexOf(a) + 1} hot={horizon === "immediate"} />)}
          </section>
        );
      })}
      <Card>
        <SectionHeader title="Veri kaynağı" />
        <ProvenanceList items={d.provenance} sample={isSample} />
      </Card>
    </div>
  );
}
