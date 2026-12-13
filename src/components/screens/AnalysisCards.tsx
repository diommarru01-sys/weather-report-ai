"use client";

import { Alert, Badge, Card } from "../ui";
import { useSimulation } from "../simulationStore";
import { DISTRICTS } from "../regions";
import type { SimulationAnalysisRequest, SimulationAnalysisResponse } from "@/lib/contracts";

const nums = (x: unknown, out: Set<number> = new Set()): Set<number> => {
  if (typeof x === "number") out.add(x);
  else if (x && typeof x === "object") Object.values(x).forEach((y) => nums(y, out));
  return out;
};

/**
 * Frontend safety net (does not replace backend verification): flags AQI values, concentrations,
 * percentages or "emisyon payı" wording whose numbers are not in the request the user sent.
 * The contract forbids GPT from producing unverified AQI, emission shares or future concentrations.
 */
export function unverifiedClaims(d: SimulationAnalysisResponse, req: SimulationAnalysisRequest | undefined): string[] {
  const allowed = nums([req ?? {}, d.scenarioEaqi, d.scenarioIndicator ?? {}]);
  const texts = [d.summaryTr, ...d.impacts.map((i) => i.textTr), ...d.assumptionsTr, ...d.uncertaintiesTr, ...d.recommendationsTr];
  const found = new Set<string>();
  for (const t of texts) {
    if (/emisyon\s+pay/i.test(t)) found.add("“emisyon payı” ifadesi");
    if (/(komşu\s+ilçe|ilçeler?\s+(arası|sınır)|ilçe\s+sınır|yayıl(ım|ır|acak|ıyor))/i.test(t)) found.add("ilçeler arası yayılım ifadesi");
    for (const m of t.matchAll(/(\d+(?:[.,]\d+)?)\s*(µg|μg|%|mg\/m)/gi)) if (!allowed.has(Number(m[1].replace(",", ".")))) found.add(`${m[1]} ${m[2]}`);
    for (const m of t.matchAll(/(?:E?AQI|hava kalitesi indeksi)[^\d\n]{0,12}(\d+(?:[.,]\d+)?)/gi)) if (!allowed.has(Number(m[1].replace(",", ".")))) found.add(`AQI ${m[1]}`);
  }
  return [...found];
}

const TOPIC: Record<string, string> = { clothing: "Kıyafet", outdoor: "Açık hava", air_quality: "Hava kalitesi", health: "Sağlık", other: "Diğer" };
const CONF: Record<string, string> = { insufficient: "yetersiz", low: "düşük", medium: "orta", high: "yüksek" };

/**
 * Cards for the future GPT scenario analysis (POST /api/simulation/analyze).
 * Renders ONLY what the backend returned; before that it shows an honest empty state.
 */
export function AnalysisCards() {
  const { d: sim, selected } = useSimulation();
  const analysis = sim.analysis;
  const districtName = DISTRICTS.find((x) => x.id === selected)?.nameTr ?? selected;

  if (analysis.status === "idle")
    return <p className="text-xs text-fg-mute">Yapay zekâ analizi henüz çalıştırılmadı. Sonuç yalnızca backend gerçekten döndürürse burada kartlar halinde görünür.</p>;
  if (analysis.status === "loading") return <p role="status" className="text-sm text-fg-soft">Senaryo analiz ediliyor…</p>;
  if (analysis.status === "error")
    return <Alert tone={analysis.unavailable ? "amber" : "red"} role={analysis.unavailable ? "status" : "alert"} title={analysis.unavailable ? "Yapay zekâ analizi henüz bağlı değil." : "Analiz alınamadı."}>{analysis.error}</Alert>;

  const d = analysis.data!;
  const claims = unverifiedClaims(d, analysis.req);
  const list = (title: string, items: string[]) =>
    items.length > 0 && (
      <Card>
        <p className="text-xs font-semibold uppercase tracking-widest text-neon">{title}</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-fg">{items.map((t, i) => (<li key={i}>{t}</li>))}</ul>
      </Card>
    );
  return (
    <div className="space-y-3" aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="violet">yapay zekâ senaryo analizi — simülasyon</Badge>
        <Badge tone="cyan">hedef ilçe: {d.district?.nameTr ?? districtName}</Badge>
        <Badge tone="neutral">{d.generator.provider} · {d.generator.model}</Badge>
        <Badge tone={d.numbersVerified ? "green" : "amber"}>{d.numbersVerified ? "sayılar doğrulandı" : "sayılar doğrulanamadı"}</Badge>
      </div>
      {claims.length > 0 && (
        <Alert tone="red" role="alert" title="Doğrulanamayan sayısal ifade olabilir.">
          Metinde gönderilen girdilerde bulunmayan değerler var ({claims.join(", ")}). Yapay zekâ doğrulanmamış AQI, emisyon payı, ilçeler arası kirlilik yayılımı veya gelecek konsantrasyonu üretmemelidir; bu değerlere güvenmeyin.
        </Alert>
      )}
      {!d.numbersVerified && <Alert tone="amber" role="status">Metindeki sayılar girdiyle doğrulanamadı; değerleri kontrol edin.</Alert>}
      {analysis.usedFallback && <Alert tone="amber" role="status">Temel veri önbellekteki eski kayıttan geldi.</Alert>}
      <Card glow><p className="text-sm leading-relaxed text-fg">{d.summaryTr}</p></Card>
      {d.impacts.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {d.impacts.map((im, i) => (
            <Card key={i}>
              <p className="flex items-center justify-between text-xs font-semibold uppercase tracking-widest text-fg-mute">{TOPIC[im.topic] ?? "Diğer"}<span>güven: {CONF[im.confidence] ?? im.confidence}</span></p>
              <p className="mt-1 text-sm text-fg">{im.textTr}</p>
            </Card>
          ))}
        </div>
      )}
      {list("Varsayımlar", d.assumptionsTr)}
      {list("Belirsizlikler", d.uncertaintiesTr)}
      {list("Öneriler", d.recommendationsTr)}
      <p className="text-xs text-fg-mute">{d.disclaimerTr} Bu sonuç gerçek ölçüm veya gerçek tahmin değildir.</p>
    </div>
  );
}
