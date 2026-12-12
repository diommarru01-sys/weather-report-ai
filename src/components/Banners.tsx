import type { DataOrigin, Provenance } from "@/lib/contracts";

const ORIGIN: Record<DataOrigin, { label: string; cls: string }> = {
  measurement: { label: "ölçüm", cls: "bg-emerald-100 text-emerald-900" },
  model: { label: "model", cls: "bg-sky-100 text-sky-900" },
  forecast: { label: "tahmin", cls: "bg-indigo-100 text-indigo-900" },
  fallback: { label: "yedek veri", cls: "bg-amber-100 text-amber-900" },
  simulation: { label: "simülasyon", cls: "bg-purple-100 text-purple-900" },
};

export function OriginBadge({ origin }: { origin: DataOrigin }) {
  const o = ORIGIN[origin];
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${o.cls}`}>
      {o.label}
    </span>
  );
}

export function SampleBanner() {
  return (
    <div
      role="status"
      className="rounded-lg border-2 border-dashed border-amber-500 bg-amber-50 px-4 py-3 text-sm text-amber-950"
    >
      <strong>⚠ Örnek veri.</strong> Bu ekrandaki değerler arayüz geliştirmek için
      uydurulmuş sentetik verilerdir; gerçek ölçüm veya model çıktısı değildir.
    </div>
  );
}

export function FallbackBanner() {
  return (
    <div
      role="status"
      className="rounded-lg border-2 border-amber-500 bg-amber-100 px-4 py-3 text-sm text-amber-950"
    >
      <strong>Yedek veri kullanılıyor.</strong> Canlı veri kaynağına ulaşılamadı; gösterilen
      değerler güncel olmayabilir.
    </div>
  );
}

export function ProvenanceList({ items }: { items: Provenance[] }) {
  return (
    <ul className="space-y-1 text-xs text-slate-600">
      {items.map((p, i) => (
        <li key={i} className="flex flex-wrap items-center gap-2">
          <OriginBadge origin={p.origin} />
          <span>{p.source}</span>
          <span className="text-slate-400">·</span>
          <time dateTime={p.fetchedAt}>{formatTime(p.fetchedAt)}</time>
          {p.note && <span className="text-slate-500">— {p.note}</span>}
        </li>
      ))}
    </ul>
  );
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
