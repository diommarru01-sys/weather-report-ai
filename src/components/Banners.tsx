import type { DataOrigin, Provenance } from "@/lib/contracts";
import { Alert, Badge, type Tone } from "./ui";

const ORIGIN: Record<DataOrigin, { label: string; tone: Tone }> = {
  measurement: { label: "ölçüm", tone: "green" },
  model: { label: "model", tone: "cyan" },
  forecast: { label: "tahmin", tone: "violet" },
  fallback: { label: "yedek veri", tone: "amber" },
  simulation: { label: "simülasyon", tone: "violet" },
};

export function OriginBadge({ origin }: { origin: DataOrigin }) {
  const o = ORIGIN[origin];
  return <Badge tone={o.tone}>{o.label}</Badge>;
}

/** Distinguishes synthetic sample data from real model/forecast data and live fallback. */
export function DataKindBadge({ isSample, origin }: { isSample: boolean; origin?: DataOrigin }) {
  if (isSample) return <Badge tone="amber">örnek (sentetik) veri</Badge>;
  if (!origin) return null;
  return <OriginBadge origin={origin} />;
}

export function SampleBanner() {
  return (
    <Alert tone="amber" role="status" title="⚠ Örnek veri.">
      Bu ekrandaki değerler arayüz geliştirmek için uydurulmuş sentetik verilerdir; gerçek ölçüm veya model çıktısı değildir.
    </Alert>
  );
}

export function FallbackBanner() {
  return (
    <Alert tone="amber" role="status" title="Yedek veri kullanılıyor.">
      Canlı veri kaynağına ulaşılamadı; gösterilen değerler güncel olmayabilir.
    </Alert>
  );
}

export function ProvenanceList({ items, sample = false }: { items: Provenance[]; sample?: boolean }) {
  return (
    <ul className="space-y-1.5 text-xs text-fg-soft">
      {items.map((p, i) => (
        <li key={i} className="flex flex-wrap items-center gap-2">
          <DataKindBadge isSample={sample} origin={p.origin} />
          <span>{p.source}</span>
          <span className="text-fg-mute">·</span>
          <time dateTime={p.fetchedAt}>{formatTime(p.fetchedAt)}</time>
          {p.note && <span className="text-fg-mute">— {p.note}</span>}
        </li>
      ))}
    </ul>
  );
}

export function ErrorBox({ children }: { children: React.ReactNode }) {
  return <Alert tone="red" role="alert">{children}</Alert>;
}

export function Loading() {
  return <p className="p-6 text-fg-mute">Yükleniyor…</p>;
}

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleString("tr-TR", {
    timeZone: "Europe/Istanbul",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}
