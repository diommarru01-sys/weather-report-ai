"use client";

import { useState } from "react";
import type { OutdoorActivity, OutdoorHours, OutdoorHourPoint } from "@/lib/contracts";
import { normalizeOutdoorHours } from "../api/normalize";
import { DataKindBadge, ErrorBox, FallbackBanner, Loading, ProvenanceList } from "../Banners";
import { EEA_ADVICE } from "../healthEea";
import { conflictsWithEea, RATING_STYLE } from "../outdoorRating";
import { useLiveApi } from "../useLiveApi";
import { Alert, Badge, Card, Chip, SectionHeader } from "../ui";

const ACTIVITIES: Array<{ id: OutdoorActivity; label: string }> = [
  { id: "default", label: "Günlük kullanım" },
  { id: "walking", label: "Yürüyüş" },
  { id: "running", label: "Koşu" },
  { id: "cycling", label: "Bisiklet" },
];

const fmt = (iso: string, o: Intl.DateTimeFormatOptions) => new Date(iso).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", ...o });
const hh = (iso: string) => fmt(iso, { hour: "2-digit", minute: "2-digit" });
const dayName = (iso: string) => fmt(iso, { weekday: "long", day: "numeric", month: "long" });
const n1 = (v: number | null, unit: string) => (v == null ? "—" : `${Math.round(v * 10) / 10} ${unit}`);

/** Contiguous runs of hours with the same rating, e.g. "09:00–11:00". */
function windows(hours: OutdoorHourPoint[], rating: "suitable"): string[] {
  const out: string[] = [];
  let start: OutdoorHourPoint | null = null;
  let prev: OutdoorHourPoint | null = null;
  const flush = () => { if (start && prev) out.push(start === prev ? `${dayName(start.time)} ${hh(start.time)}` : `${dayName(start.time)} ${hh(start.time)}–${hh(prev.time)}`); };
  for (const h of hours) {
    const contiguous = prev && new Date(h.time).getTime() - new Date(prev.time).getTime() === 3_600_000;
    if (h.rating === rating) {
      if (start && contiguous && prev?.rating === rating) prev = h;
      else { flush(); start = h; prev = h; }
    } else { flush(); start = null; prev = null; }
  }
  flush();
  return out;
}

export function OutdoorHoursCard({ sample }: { sample: boolean }) {
  const [activity, setActivity] = useState<OutdoorActivity>("default");
  const st = useLiveApi<OutdoorHours>(`/api/lifestyle/outdoor-hours?activity=${activity}`, normalizeOutdoorHours);
  const [open, setOpen] = useState<string | null>(null);

  return (
    <Card>
      <SectionHeader
        title="Açık havada ne zaman uygun?"
        hint="Saatlik EU AQI + hava durumu (yağış, rüzgâr, sıcaklık) birlikte değerlendirilir"
        right={<Badge tone="violet">model tahmini</Badge>}
      />
      <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Etkinlik türü">
        {ACTIVITIES.map((a) => (
          <Chip key={a.id} active={activity === a.id} onClick={() => { setActivity(a.id); setOpen(null); }}>{a.label}</Chip>
        ))}
      </div>
      <Body st={st} sample={sample} open={open} setOpen={setOpen} />
    </Card>
  );
}

function Body({ st, sample, open, setOpen }: { st: ReturnType<typeof useLiveApi<OutdoorHours>>; sample: boolean; open: string | null; setOpen: (t: string | null) => void }) {
  if (!st.available)
    return <Alert tone="amber" role="status" title="Canlı backend gerekli.">Açık hava saat önerileri yalnızca canlı backend&apos;den gelir; örnek (sentetik) değerlendirme üretilmez.</Alert>;
  if (st.loading) return <Loading label="Açık hava saatleri hesaplanıyor…" />;
  const d = st.response?.data;
  if (!d) return <ErrorBox onRetry={st.retry} hint="Örnek veri gösterilmez.">{st.error ?? "Açık hava saatleri alınamadı."}</ErrorBox>;

  const flagged = d.hours.filter((h) => conflictsWithEea(h.categoryId, h.rating, h.reasonsTr));
  const suitable = windows(d.hours, "suitable");
  const days: Array<{ label: string; hours: OutdoorHourPoint[] }> = [];
  for (const h of d.hours) {
    const label = dayName(h.time);
    const last = days[days.length - 1];
    if (last && last.label === label) last.hours.push(h);
    else days.push({ label, hours: [h] });
  }
  const sel = d.hours.find((h) => h.time === open) ?? null;

  return (
    <div className="space-y-4">
      {st.response?.usedFallback && <FallbackBanner />}
      <Alert tone="cyan" role="note" title="Güvenlik garantisi değildir.">
        Bu değerlendirme genel bir yönlendirmedir; açık havanın sağlık açısından güvenli olduğunu garanti etmez. Belirtileriniz veya sağlık durumunuz varsa bir sağlık profesyoneline danışın.
      </Alert>
      {flagged.length > 0 && (
        <Alert tone="amber" role="status" title={`${flagged.length} saatte EEA ile çelişen değerlendirme.`}>
          Backend bu saatlerde, hava durumundan kaynaklanmayan bir gerekçe olmadan, Avrupa Çevre Ajansı&apos;nın (EEA) genel nüfus mesajından daha kısıtlayıcı bir derecelendirme veriyor.
          Bu saatler <span aria-hidden>⚑</span> ile işaretlendi; backend ekibine bildirilmek üzere kaydedildi. EEA&apos;ya göre iyi/makul/orta düzeyde genel nüfus için olağan açık hava etkinlikleri sürdürülebilir.
        </Alert>
      )}

      <div>
        <p className="text-xs font-semibold uppercase tracking-widest text-mint">Uygun görünen saatler</p>
        {d.hasSuitableHour && suitable.length ? (
          <ul className="mt-1 list-disc pl-5 text-sm text-fg">{suitable.map((w) => (<li key={w}>{w}</li>))}</ul>
        ) : (
          <p className="mt-1 text-sm text-fg-soft">{d.noneSuitableNoteTr ?? "Bu etkinlik için uygun saat bulunamadı."}</p>
        )}
      </div>

      <div className="space-y-3">
        {days.map((day) => (
          <div key={day.label}>
            <p className="mb-1.5 text-xs font-semibold capitalize text-fg-mute">{day.label}</p>
            <ul className="grid grid-cols-4 gap-1.5 sm:grid-cols-6 lg:grid-cols-8">
              {day.hours.map((h) => {
                const r = RATING_STYLE[h.rating];
                const flag = conflictsWithEea(h.categoryId, h.rating, h.reasonsTr);
                return (
                  <li key={h.time}>
                    <button
                      type="button"
                      onClick={() => setOpen(open === h.time ? null : h.time)}
                      aria-pressed={open === h.time}
                      aria-label={`${hh(h.time)} ${h.ratingTr}${flag ? " (EEA ile çelişiyor)" : ""}`}
                      className={`w-full rounded-lg bg-ink-800 px-1 py-1.5 text-center ring-1 ${open === h.time ? "ring-neon" : "ring-line"} hover:bg-ink-700`}
                    >
                      <span className="block text-xs font-semibold text-fg">{hh(h.time)}</span>
                      <span className="mt-0.5 block h-1.5 rounded-full" style={{ background: r.color }} aria-hidden />
                      <span className="mt-0.5 block text-[10px] leading-tight text-fg-soft">{h.ratingTr || r.labelTr}{flag ? " ⚑" : ""}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>

      {sel ? (
        <div className="rounded-xl border border-line bg-ink-800/60 p-3 text-sm" aria-live="polite">
          <p className="font-semibold text-fg">{dayName(sel.time)} {hh(sel.time)} — {sel.ratingTr}</p>
          <p className="text-xs text-fg-mute">EU AQI {sel.eaqi ?? "—"} · {sel.categoryLabelTr ?? "kategori yok"} · {n1(sel.weather.temperature, "°C")} (hissedilen {n1(sel.weather.apparentTemperature, "°C")}) · rüzgâr {n1(sel.weather.windSpeed, "km/sa")} · yağış {n1(sel.weather.precipitation, "mm")}</p>
          <ul className="mt-1 list-disc pl-5 text-xs text-fg-soft">{sel.reasonsTr.map((r, i) => (<li key={i}>{r}</li>))}</ul>
          {conflictsWithEea(sel.categoryId, sel.rating, sel.reasonsTr) && sel.categoryId && (
            <p className="mt-2 text-xs text-orange-signal">⚑ EEA genel nüfus mesajı: {EEA_ADVICE[sel.categoryId].general.tr} Bu saat için backend derecelendirmesi bundan daha kısıtlayıcıdır ve hava durumuyla açıklanmıyor.</p>
          )}
        </div>
      ) : (
        <p className="text-xs text-fg-mute">Gerekçeyi görmek için bir saate dokunun.</p>
      )}

      <div className="flex flex-wrap items-center gap-3 text-xs text-fg-soft">
        {(["suitable", "caution", "unsuitable", "insufficient_data"] as const).map((k) => (
          <span key={k} className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-5 rounded-sm" style={{ background: RATING_STYLE[k].color }} aria-hidden />{RATING_STYLE[k].labelTr}</span>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs text-fg-mute"><DataKindBadge isSample={sample} origin="forecast" /><span>Tahmin ölçüm değildir.</span></div>
      <ProvenanceList items={d.provenance} sample={sample} />
    </div>
  );
}
