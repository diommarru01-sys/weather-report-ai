"use client";

import dynamic from "next/dynamic";
import { EAQI_CATEGORIES, type DistrictId } from "@/lib/contracts";
import { ErrorBox, ProvenanceList, formatTime } from "../Banners";
import { DISTRICTS, NO_DATA_COLOR, regionColor, useRegions } from "../regions";
import { Alert, Badge, Chip } from "../ui";

// Leaflet touches `window`: client only.
const DistrictMap = dynamic(() => import("./DistrictMap"), {
  ssr: false,
  loading: () => <div className="h-80 animate-pulse rounded-xl bg-ink-800 sm:h-[28rem]" />,
});

export function DistrictLegend() {
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-fg-soft" aria-label="EU AQI renk skalası">
      {EAQI_CATEGORIES.map((c) => (
        <li key={c.id} className="flex items-center gap-1.5">
          <span className="inline-block h-3 w-5 rounded-sm opacity-80" style={{ background: c.color }} aria-hidden />
          {c.labelTr}
        </li>
      ))}
      <li className="flex items-center gap-1.5">
        <span className="inline-block h-3 w-5 rounded-sm opacity-60" style={{ background: NO_DATA_COLOR }} aria-hidden />
        Veri yok
      </li>
    </ul>
  );
}

/**
 * Reusable district map block: labelled map + legend + district buttons + source/disclaimer.
 * `mode="live"` (Bugün) and `mode="simulation"` share it; the colours are ALWAYS live model data —
 * a scenario AQI is never computed in the frontend.
 */
export function DistrictMapPanel({
  mode, selectedId, onSelect, modifiedIds, heightClass,
}: {
  mode: "live" | "simulation";
  selectedId: DistrictId | null;
  onSelect: (id: DistrictId) => void;
  modifiedIds?: ReadonlySet<string>;
  heightClass?: string;
}) {
  const reg = useRegions();
  const src = reg.data?.provenance[0] ?? reg.data?.regions.find((r) => r.provenance.length)?.provenance[0];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {mode === "live" ? <Badge tone="cyan">canlı model verisi haritası</Badge> : <Badge tone="violet">simülasyon haritası · hedef ilçeyi seçin</Badge>}
        {mode === "simulation" && <span className="text-xs text-fg-mute">Renkler canlı model AQI&apos;sıdır; senaryo AQI&apos;sı hesaplanmadı. Mor kesikli çerçeve: girdileri değiştirilmiş ilçe.</span>}
      </div>

      {!reg.available && <Alert tone="amber" role="status" title="Canlı backend gerekli.">İlçe bazlı değerler yalnızca canlı backend&apos;den gelir; örnek değer üretilmez. Sınırlar gösterilir, ilçeler gri kalır.</Alert>}
      {reg.available && !reg.loading && !reg.data && <ErrorBox onRetry={reg.retry} hint="Veri yokken ilçeler gri gösterilir; örnek değer üretilmez.">{reg.error ?? "İlçe verisi alınamadı."}</ErrorBox>}
      {reg.response?.usedFallback && <Alert tone="amber" role="status">İlçe verisi önbellekteki eski kayıttan geldi; güncel olmayabilir.</Alert>}

      <DistrictMap byId={reg.byId} selectedId={selectedId} onSelect={onSelect} modifiedIds={modifiedIds} heightClass={heightClass} />
      <DistrictLegend />

      <div className="flex flex-wrap gap-2" role="group" aria-label="İlçe seçimi">
        {DISTRICTS.map((d) => (
          <Chip key={d.id} active={selectedId === d.id} color={regionColor(reg.byId[d.id])} onClick={() => onSelect(d.id)}>
            {d.nameTr}
            {modifiedIds?.has(d.id) ? " ✎" : ""}
          </Chip>
        ))}
      </div>

      <p className="text-xs leading-relaxed text-fg-mute">
        <strong className="text-fg-soft">Nasıl okunmalı?</strong> Renkler, yaklaşık 11 km&apos;lik bölgesel model hücresinin idari alanlara görsel aktarımıdır; ilçe geneli bir ölçüm değildir.
        Aynı model hücresine düşen ilçeler aynı değeri ve rengi alır, yapay fark üretilmez. Veri yoksa ilçe gri gösterilir.
        {src && <> Kaynak: {src.source}{reg.data ? `, ${formatTime(reg.data.generatedAt)}` : ""}.</>} İlçe sınırları © OpenStreetMap katkıcıları (ODbL), geoBoundaries aracılığıyla.
      </p>
      {reg.data && reg.data.noteTr && <p className="text-xs text-fg-mute">{reg.data.noteTr}</p>}
      {reg.data && src && <ProvenanceList items={reg.data.provenance.length ? reg.data.provenance : src ? [src] : []} />}
    </div>
  );
}
