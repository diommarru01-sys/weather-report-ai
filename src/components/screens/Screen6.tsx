"use client";

import { useState } from "react";
import type { AirQualitySnapshot, PriorityList, ReportSection, SourceAnalysis } from "@/lib/contracts";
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

function ReportBody({ req, airIsLive }: { req: { snapshot: AirQualitySnapshot; sources: SourceAnalysis; priorities: PriorityList }; airIsLive: boolean }) {
  const { response, loading, error, isSample } = useApi("/api/report");
  const [copied, setCopied] = useState(false);
  if (loading) return <p className="p-6 text-fg-mute">Rapor hazırlanıyor…</p>;
  const r = response?.data;
  if (!r) return <ErrorBox>{error ?? "Rapor alınamadı."}</ErrorBox>;

  const text = r.sections.map((s) => `${s.titleTr}\n${s.bodyTr}`).join("\n\n");
  const immediate = req.priorities.actions.filter((a) => a.horizon === "immediate");
  const longTerm = req.priorities.actions.filter((a) => a.horizon === "long_term");
  const summary = r.sections.find((s) => s.id === "current_status");

  return (
    <div className="space-y-5">
      <div className="no-print space-y-3">
        {isSample && <SampleBanner />}
        {isSample && airIsLive && (
          <Alert tone="amber" title="Dikkat:">
            Bu rapor örnek (sentetik) verilerden oluşturulmuştur; Bugün ekranındaki canlı model verisiyle eşleşmez.
          </Alert>
        )}
      </div>

      <Card glow>
        <div className="flex flex-wrap items-start gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-neon">Yönetici özeti · Karabük hava kalitesi</p>
            <p className="mt-1 text-sm text-fg-soft">
              Hazırlanma: {formatTime(r.generatedAt)} · <Badge tone={r.generator === "gemini" ? "violet" : "neutral"}>{r.generator === "gemini" ? "Yapay zekâ (Gemini)" : "Şablon tabanlı"}</Badge>{" "}
              {r.numbersVerified ? <Badge tone="green">sayılar doğrulandı</Badge> : null}
            </p>
          </div>
          <div className="no-print ml-auto flex gap-2">
            <Button onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}>{copied ? "✓ Kopyalandı" : "Kopyala"}</Button>
            <Button variant="primary" onClick={() => window.print()}>Yazdır / PDF</Button>
          </div>
        </div>
        {summary && <p className="mt-4 text-lg font-medium leading-snug">{summary.bodyTr}</p>}
      </Card>

      {!r.numbersVerified && (
        <Alert tone="red" role="alert" title="Uyarı:">
          Rapordaki sayılar girdi verisiyle doğrulanamadı. Kullanmadan önce kontrol edin.
        </Alert>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {r.sections
          .filter((s) => s.id !== "current_status" && s.id !== "action_plan")
          .map((s) => (
            <Card key={s.id}>
              <div className="flex items-start gap-3">
                <span className="font-mono text-sm font-bold text-neon">{NUM[s.id]}</span>
                <div>
                  <h2 className="font-semibold">{s.titleTr}</h2>
                  <p className="mt-1 text-sm leading-relaxed text-fg-soft">{s.bodyTr}</p>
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
              <div>
                <h2 className="font-semibold">{s.titleTr}</h2>
                <p className="mt-1 text-sm text-fg-soft">{s.bodyTr}</p>
              </div>
            </div>
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              <Plan title="Kısa vadeli — hemen uygulanabilir" tone="text-mint" items={immediate.map((a) => a.titleTr)} />
              <Plan title="Uzun vadeli" tone="text-neon" items={longTerm.map((a) => a.titleTr)} />
            </div>
          </Card>
        ))}

      <p className="text-xs text-fg-mute">{r.disclaimerTr}</p>
    </div>
  );
}

export function Screen6() {
  const a = useApi("/api/air/current");
  const b = useApi("/api/analysis/sources");
  const c = useApi("/api/analysis/priorities");
  if (a.loading || b.loading || c.loading) return <Loading />;
  const snapshot = a.response?.data, sources = b.response?.data, priorities = c.response?.data;
  if (!snapshot || !sources || !priorities) return <ErrorBox>{a.error ?? b.error ?? c.error ?? "Rapor için gerekli veriler alınamadı."}</ErrorBox>;
  const full: AirQualitySnapshot = {
    ...snapshot,
    weather: snapshot.weather ?? [],
    stations: snapshot.stations ?? [],
    currentCategory: snapshot.currentCategory ?? null,
  };
  return <ReportBody req={{ snapshot: full, sources, priorities }} airIsLive={!a.isSample} />;
}
