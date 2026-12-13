"use client";

import { useState } from "react";
import type { PriorityList, ReportSection } from "@/lib/contracts";
import { useApi } from "../useApi";
import { ErrorBox, Loading, SampleBanner, formatTime } from "../Banners";
import { Alert, Badge, Button, Card } from "../ui";

const NUM: Record<ReportSection["id"], string> = {
  current_status: "01", possible_sources: "02", evidence: "03", uncertainties: "04",
  priority_actions: "05", missing_data: "06", action_plan: "07",
};

function Plan({ title, tone, items }: { title: string; tone: string; items: string[] }) {
  return (
    <div className="rounded-xl bg-ink-900/60 p-4 ring-1 ring-line">
      <h3 className={`text-sm font-bold ${tone}`}>{title}</h3>
      {items.length === 0 ? (
        <p className="mt-2 text-sm text-fg-mute">Öneri yok.</p>
      ) : (
        <ol className="mt-2 space-y-2">
          {items.map((t, i) => (
            <li key={i} className="flex gap-2 text-sm text-fg-soft">
              <span className="font-mono text-xs text-fg-mute">{i + 1}.</span>
              {t}
            </li>
          ))}
        </ol>
      )}
      <p className="mt-3 text-[11px] text-fg-mute">Faydalar potansiyeldir, gerçekleşmiş sonuç değildir.</p>
    </div>
  );
}

const GENERATOR: Record<"gemini" | "template", { label: string; tone: "violet" | "neutral"; note: string }> = {
  gemini: { label: "Yapay zekâ (Gemini) ile yazıldı", tone: "violet", note: "Metin bir dil modeli tarafından üretildi; sayıları ayrıca doğrulanmalıdır." },
  template: { label: "Şablon / kural tabanlı rapor", tone: "neutral", note: "Bu metin bir dil modeli tarafından üretilmedi; kural tabanlı analiz çıktısından şablonla oluşturuldu." },
};

function ReportBody({ priorities, priError }: { priorities: PriorityList | null; priError: string | null }) {
  const { response, loading, error, isSample, retry } = useApi("/api/report");
  const [copied, setCopied] = useState(false);
  if (loading) return <Loading label="Rapor hazırlanıyor…" />;
  const r = response?.data;
  if (!r) return <ErrorBox onRetry={retry} hint={isSample ? undefined : "Örnek rapor gösterilmez."}>{error ?? "Rapor alınamadı."}</ErrorBox>;

  const text = r.sections.map((s) => `${s.titleTr}\n${s.bodyTr}`).join("\n\n");
  const immediate = priorities?.actions.filter((a) => a.horizon === "immediate") ?? [];
  const longTerm = priorities?.actions.filter((a) => a.horizon === "long_term") ?? [];
  const summary = r.sections.find((s) => s.id === "current_status");
  const gen = GENERATOR[r.generator];

  return (
    <div className="space-y-5">
      <div className="no-print space-y-3">{isSample && <SampleBanner />}</div>

      <Card glow>
        <div className="flex flex-wrap items-start gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-neon">Yönetici özeti · Karabük hava kalitesi</p>
            <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-fg-soft">
              Hazırlanma: {formatTime(r.generatedAt)}
              <Badge tone={gen.tone}>{gen.label}</Badge>
              {r.numbersVerified ? <Badge tone="green">sayılar doğrulandı</Badge> : <Badge tone="red">sayılar doğrulanmadı</Badge>}
            </p>
            <p className="mt-1 text-xs text-fg-mute">{gen.note}</p>
          </div>
          <div className="no-print ml-auto flex gap-2">
            <Button onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}>{copied ? "✓ Kopyalandı" : "Kopyala"}</Button>
            <Button variant="primary" onClick={() => window.print()}>Yazdır / PDF</Button>
          </div>
        </div>
        {summary && <p className="mt-4 whitespace-pre-line text-lg font-medium leading-snug">{summary.bodyTr}</p>}
      </Card>

      {!r.numbersVerified && (
        <Alert tone="red" role="alert" title="Uyarı:">
          Rapordaki sayılar girdi verisiyle programatik olarak doğrulanmadı. Kullanmadan önce kontrol edin.
        </Alert>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {r.sections
          .filter((s) => s.id !== "current_status" && s.id !== "action_plan")
          .map((s) => (
            <Card key={s.id}>
              <div className="flex items-start gap-3">
                <span className="font-mono text-sm font-bold text-neon">{NUM[s.id]}</span>
                <div className="min-w-0">
                  <h2 className="font-semibold">{s.titleTr}</h2>
                  <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-fg-soft">{s.bodyTr}</p>
                  {s.bodyTr.includes("%") && (
                    <p className="mt-2 text-xs text-violet-signal">Bu bölümdeki yüzdeler deneysel hipotez puanlarıdır; emisyon katkı payı değildir.</p>
                  )}
                </div>
              </div>
            </Card>
          ))}
      </div>

      {r.sections
        .filter((s) => s.id === "action_plan")
        .map((s) => (
          <Card key={s.id} glow>
            <div className="flex items-start gap-3">
              <span className="font-mono text-sm font-bold text-neon">{NUM[s.id]}</span>
              <div className="min-w-0">
                <h2 className="font-semibold">{s.titleTr}</h2>
                <p className="mt-1 whitespace-pre-line break-words text-sm text-fg-soft">{s.bodyTr}</p>
              </div>
            </div>
            {!priorities && (
              <div className="mt-4">
                <Alert tone="amber" title="Kısa/uzun vadeli liste gösterilemiyor:">
                  {priError ?? "Öncelik verisi alınamadı."}
                </Alert>
              </div>
            )}
            {priorities && (
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                <Plan title="Kısa vadeli — hemen uygulanabilir" tone="text-mint" items={immediate.map((a) => a.titleTr)} />
                <Plan title="Uzun vadeli" tone="text-neon" items={longTerm.map((a) => a.titleTr)} />
              </div>
            )}
          </Card>
        ))}

      <p className="text-xs text-fg-mute">{r.disclaimerTr}</p>
    </div>
  );
}

export function Screen6() {
  // The plan cards use the same priorities snapshot as the Öncelik screen.
  const pr = useApi("/api/analysis/priorities");
  if (pr.loading) return <Loading label="Rapor için öncelik verisi alınıyor…" />;
  return <ReportBody priorities={pr.response?.data ?? null} priError={pr.error} />;
}
