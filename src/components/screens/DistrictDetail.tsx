"use client";

import { EAQI_CATEGORIES, type DistrictId, type Pollutant } from "@/lib/contracts";
import { ProvenanceList, formatTime } from "../Banners";
import { textOn } from "../eaqi";
import { POLLUTANT_NAMES } from "../pollutantInfo";
import { DISTRICTS, regionColor, useRegions } from "../regions";
import { Alert, Card } from "../ui";

const POLS: Pollutant[] = ["pm2_5", "pm10", "no2", "so2", "co", "o3"];

/** Pollutant values + data time of the clicked district (model data, not a district-wide measurement). */
export function DistrictDetail({ id }: { id: DistrictId | null }) {
  const reg = useRegions();
  if (!id) return <p className="text-sm text-fg-mute">Ayrıntı için haritadan veya düğmelerden bir ilçe seçin.</p>;
  const name = DISTRICTS.find((d) => d.id === id)?.nameTr ?? id;
  const r = reg.byId[id];
  if (!reg.available) return null;
  if (!r || !r.dataAvailable || !r.current)
    return (
      <Card>
        <h3 className="text-base font-semibold text-fg">{name}</h3>
        <Alert tone="amber" role="status" title="Veri mevcut değil.">Bu ilçe için backend güncel değer döndürmedi; değer gösterilmiyor.</Alert>
      </Card>
    );
  const color = regionColor(r);
  const cat = EAQI_CATEGORIES.find((c) => c.id === r.eaqiCategoryId);
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-base font-semibold text-fg">{name}</h3>
        <span className="rounded-full px-3 py-0.5 text-sm font-bold" style={{ background: color, color: textOn(color) }}>
          EU AQI {r.current.eaqi == null ? "—" : Math.round(r.current.eaqi)} · {r.eaqiCategoryLabelTr ?? cat?.labelTr ?? "kategori yok"}
        </span>
        <span className="text-xs text-fg-mute">Veri zamanı: {formatTime(r.current.time)}</span>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
        {POLS.map((p) => {
          const v = r.current![p];
          return (
            <div key={p} className="rounded-lg bg-ink-800/70 p-2 ring-1 ring-line">
              <dt className="text-xs text-fg-mute">{POLLUTANT_NAMES[p]}</dt>
              <dd className="font-bold tabular-nums">{v == null ? <span className="text-sm font-semibold text-fg-mute">Veri mevcut değil</span> : <>{v} <span className="text-xs font-normal text-fg-mute">µg/m³</span></>}</dd>
            </div>
          );
        })}
      </dl>
      {r.sameGridWith.length > 0 && (
        <p className="mt-2 text-xs text-amber-signal">Aynı model hücresini paylaşan ilçeler: {r.sameGridWith.join(", ")}. Değerler bu yüzden aynıdır; ilçeye özgü ölçüm değildir.</p>
      )}
      <p className="mt-2 text-xs text-fg-mute">Bölgesel model verisidir (~11 km hücre); ilçe geneli ölçümü veya istasyon verisi değildir.</p>
      <div className="mt-2"><ProvenanceList items={r.provenance} /></div>
    </Card>
  );
}
