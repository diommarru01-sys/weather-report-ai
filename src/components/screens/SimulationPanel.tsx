"use client";

import { useEffect, useState } from "react";
import type { DistrictId, OutdoorActivity, Pollutant, RegionData } from "@/lib/contracts";
import { API_MODE } from "../api/client";
import { DISTRICTS, useRegions } from "../regions";
import { POLLUTANT_NAMES } from "../pollutantInfo";
import { aqiRelevant, scenarioView, type ScenarioView } from "../scenario";
import { textOn } from "../eaqi";
import { DistrictMapPanel } from "./DistrictMapPanel";
import { Alert, Badge, Button, Card, Chip } from "../ui";
import { conflictsWithEea, RATING_STYLE } from "../outdoorRating";
import { EEA_ADVICE } from "../healthEea";
import { PollutantInfoBody } from "../PollutantInfo";
import {
  FIELDS, POLLUTANT_KEYS, PRESETS, analyzeScenario, applyPreset, buildInput, resetSimulation, retryScenario, runLocal, runScenario, selectDistrict, setActivity, setField, useSimulation,
  type Baseline, type DistrictRef, type FieldDef, type NumKey,
} from "../simulationStore";
import { AnalysisCards } from "./AnalysisCards";

const ACTIVITIES: Array<{ id: OutdoorActivity; label: string }> = [
  { id: "default", label: "Günlük kullanım" }, { id: "walking", label: "Yürüyüş" }, { id: "running", label: "Koşu" }, { id: "cycling", label: "Bisiklet" },
];
const v = (x: number | null | undefined, unit: string) => (x == null ? "—" : `${Math.round(x * 10) / 10} ${unit}`);

function baseOf(region: RegionData | undefined): Partial<Record<NumKey, number | null>> {
  const rw = region?.weather ?? null;
  const rc = region?.dataAvailable ? region.current : null;
  return {
    temperature: rw?.temperature ?? null, humidity: rw?.humidity ?? null, windSpeed: rw?.windSpeed ?? null, windDirection: rw?.windDirection ?? null, precipitation: rw?.precipitation ?? null,
    pm2_5: rc?.pm2_5 ?? null, pm10: rc?.pm10 ?? null, no2: rc?.no2 ?? null, so2: rc?.so2 ?? null, co: rc?.co ?? null, o3: rc?.o3 ?? null,
  };
}

function Field({ f, value, baseValue, onChange }: { f: FieldDef; value: string; baseValue: number | null; onChange: (s: string) => void }) {
  const [info, setInfo] = useState(false);
  const pol = f.group === "pollutant";
  const num = Number(value.replace(",", "."));
  const sliderVal = value !== "" && Number.isFinite(num) ? Math.min(Math.max(num, f.min), f.sliderMax) : (baseValue != null ? Math.min(baseValue, f.sliderMax) : f.min);
  const id = `sim-${f.key}`;
  return (
    <div className="rounded-xl border border-line bg-ink-800/50 p-3">
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-xs font-semibold text-fg">{f.label} <span className="font-normal text-fg-mute">· {f.unit}</span></label>
        {pol && (
          <button type="button" aria-expanded={info} aria-controls={`${id}-info`} aria-label={`${f.label} hakkında bilgi`} onClick={() => setInfo((o) => !o)}
            className="h-6 w-6 rounded-full bg-ink-700 text-xs font-bold text-neon ring-1 ring-line hover:bg-ink-600">ⓘ</button>
        )}
      </div>
      <div className="mt-2 flex items-center gap-3">
        <input type="range" aria-label={`${f.label} kaydırıcı`} min={f.min} max={f.sliderMax} step={f.step} value={sliderVal} onChange={(e) => onChange(e.target.value)} className="min-w-0 flex-1 accent-cyan-400" />
        <input id={id} type="number" inputMode="decimal" min={f.min} max={f.max} step={f.step} value={value} onChange={(e) => onChange(e.target.value)}
          className="w-24 rounded-lg bg-ink-800 px-2 py-1.5 text-sm text-fg ring-1 ring-line focus:outline-none focus:ring-neon" />
      </div>
      <p className="mt-1 text-[11px] text-fg-mute">Aralık {f.min}…{f.max} {f.unit}{baseValue != null ? ` · canlı model: ${Math.round(baseValue * 10) / 10}` : ""}{f.local || f.group === "pollutant" ? "" : " · yalnızca yapay zekâ analizine gider"}</p>
      {pol && info && (
        <div id={`${id}-info`} className="mt-2 space-y-1.5 rounded-lg border border-neon/30 bg-ink-900/70 p-3 text-xs leading-relaxed text-fg-soft">
          <PollutantInfoBody id={f.key as Pollutant} />
        </div>
      )}
    </div>
  );
}

/** Collapsible "what-if" panel: 13 manual inputs in one central store; sends only what the backend really returns. */
export function SimulationPanel() {
  const [open, setOpen] = useState(false);
  const [formErr, setFormErr] = useState<string | null>(null);
  const { selected, d: sim, modified, all } = useSimulation();
  const reg = useRegions();
  const region = reg.byId[selected];
  const district = DISTRICTS.find((x) => x.id === selected)!;

  // Baseline = THIS district's live model values (regions/compare, incl. humidity). Missing values stay empty, never 0.
  const baseVal = baseOf(region);
  const rc = region?.dataAvailable ? region.current : null;
  const rw = region?.weather ?? null;
  const shown = (k: NumKey) => sim.raw[k] ?? (baseVal[k] != null ? String(baseVal[k]) : "");
  const baseline: Baseline = {
    dataTime: rc?.time ?? null,
    weather: rw ? { temperature: rw.temperature, apparentTemperature: rw.apparentTemperature, windSpeed: rw.windSpeed, windDirection: rw.windDirection, precipitation: rw.precipitation } : null,
    humidity: rw?.humidity ?? null,
    pollutants: rc ? { pm2_5: rc.pm2_5, pm10: rc.pm10, no2: rc.no2, so2: rc.so2, co: rc.co, o3: rc.o3 } : null,
    eaqi: rc?.eaqi ?? null,
    eaqiCategoryId: region?.eaqiCategoryId ?? null,
  };
  const districtRef: DistrictRef = {
    id: selected,
    nameTr: district.nameTr,
    coordinates: { lat: region?.coordinates.lat ?? district.lat, lon: region?.coordinates.lon ?? district.lon },
    sameGridWith: region?.sameGridWith ?? [],
  };
  const prepared = () => {
    const { input, error } = buildInput(sim, baseVal);
    setFormErr(error);
    return error ? null : input;
  };
  // Per-district scenario overlay for the map (only districts whose pollutants were changed get an entry).
  const scenarioMap: Partial<Record<DistrictId, ScenarioView>> = {};
  for (const dd of DISTRICTS) {
    const st = all[dd.id];
    if (!st) continue;
    const bi = buildInput(st, baseOf(reg.byId[dd.id]));
    if (bi.error) continue;
    const sv = scenarioView(st, bi.input);
    if (sv) scenarioMap[dd.id] = sv;
  }
  const curInput = buildInput(sim, baseVal);
  const view = curInput.error ? null : scenarioView(sim, curInput.input);
  const assessment = sim.scenario.data;

  // Automatic, debounced (300 ms) scenario request after a pollutant change / preset. GPT is never involved.
  const baseSig = JSON.stringify([baseline.pollutants, baseline.eaqi]);
  useEffect(() => {
    if (!open || API_MODE !== "live" || reg.loading || curInput.error) return;
    if (!aqiRelevant(curInput.input) || sim.scenario.status !== "idle") return;
    const t = window.setTimeout(() => void runScenario(selected, curInput.input, baseline), 300);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, selected, sim.version, sim.scenario.status, reg.loading, baseSig]);
  const res = sim.local.data;
  const busy = sim.local.status === "loading";
  const err = formErr ?? sim.local.error;
  const usedFallback = !!sim.local.usedFallback;
  const preset = PRESETS.find((p) => p.id === sim.preset) ?? null;

  const catId = region?.eaqiCategoryId ?? null;
  const conflict = res ? conflictsWithEea(catId, res.outdoorRating, res.outdoorReasonsTr) : false;
  const rs = res ? RATING_STYLE[res.outdoorRating] : null;
  const group = (g: FieldDef["group"]) => FIELDS.filter((f) => f.group === g).map((f) => (
    <Field key={f.key} f={f} value={shown(f.key)} baseValue={baseVal[f.key] ?? null} onChange={(s) => { setFormErr(null); setField(f.key, s); }} />
  ));

  return (
    <Card>
      <button type="button" aria-expanded={open} aria-controls="sim-panel" onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between gap-3 text-left">
        <span>
          <span className="block text-base font-semibold text-fg">Senaryo simülasyonu: &ldquo;Hava şöyle olsaydı?&rdquo;</span>
          <span className="block text-xs text-fg-mute">Meteoroloji, kirletici ve varsayım değerlerini değiştirip senaryoyu inceleyin</span>
        </span>
        <span className="flex items-center gap-2"><Badge tone="violet">simülasyon</Badge><span aria-hidden className="text-fg-soft">{open ? "▲" : "▼"}</span></span>
      </button>

      {open && (
        <div id="sim-panel" className="mt-4 space-y-4">
          {API_MODE !== "live" ? (
            <Alert tone="amber" role="status" title="Canlı backend gerekli.">Simülasyon yalnızca canlı backend ile çalışır; örnek sonuç üretilmez.</Alert>
          ) : (
            <>
              <Alert tone="violet" role="note" title="Bu bir simülasyondur.">
                Girdiğiniz değerler varsayımdır; gerçek ölçüm veya gerçek tahmin değildir. Kirletici değerlerini değiştirince veya hazır senaryo seçince harita, backend&apos;in <strong>deneysel senaryo göstergesiyle</strong> otomatik güncellenir (yapay zekâdan bağımsız). Bu gösterge gerçek EU AQI değildir. Yapay zekâ AQI hesaplamaz, yalnızca senaryoyu yorumlar; kirlilik tahmini üretilmez.
              </Alert>

              <DistrictMapPanel mode="simulation" selectedId={selected} onSelect={(id) => { setFormErr(null); selectDistrict(id); }} modifiedIds={modified} scenario={scenarioMap} heightClass="h-[26rem] sm:h-[34rem]" fitPadding={28} />
              <p className="rounded-lg bg-ink-800/70 px-3 py-2 text-sm text-fg ring-1 ring-neon/30" role="status">
                Hedef ilçe: <strong>{district.nameTr}</strong> <span className="text-xs text-fg-mute">— aşağıdaki değerler, senaryolar ve analiz yalnızca bu ilçeye aittir; diğer ilçelerin girdilerini ve canlı verilerini değiştirmez.</span>
              </p>

              <section aria-label="Senaryo özeti" className="space-y-2 rounded-xl border border-line bg-ink-800/40 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-sm font-semibold text-fg">{district.nameTr} — simülasyonda belirlenen kirletici değerleri</h3>
                  <Badge tone={modified.has(selected) ? "violet" : "cyan"}>{modified.has(selected) ? "senaryo girdisi (varsayım)" : "değiştirilmedi: canlı model değerleri"}</Badge>
                </div>
                <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {POLLUTANT_KEYS.map((k) => {
                    const changed = curInput.input[k] != null;
                    const live = baseVal[k];
                    return (
                      <div key={k} className="rounded-lg bg-ink-800/70 p-2 ring-1 ring-line">
                        <dt className="text-xs text-fg-mute">{POLLUTANT_NAMES[k]}</dt>
                        <dd className="font-bold tabular-nums">
                          {shown(k) === "" ? <span className="text-sm font-semibold text-fg-mute">Veri mevcut değil</span> : <>{shown(k)} <span className="text-xs font-normal text-fg-mute">µg/m³</span></>}
                          {changed && <span className="ml-1 text-[11px] font-semibold text-violet-signal">değiştirildi{live != null ? ` (canlı: ${live})` : ""}</span>}
                        </dd>
                      </div>
                    );
                  })}
                </dl>
                {view === null && <p className="text-xs text-fg-mute">Kirletici değiştirilmedi: bu ilçenin AQI&apos;si canlı model değerinde kalır; senaryo istenmedi.</p>}
                {view?.state === "loading" && <p role="status" className="text-sm text-fg-soft">Senaryo hesaplanıyor…</p>}
                {view?.state === "error" && (
                  <Alert tone="red" role="alert" title="Senaryo alınamadı.">
                    {view.message} Sahte sonuç gösterilmez.{" "}
                    <button type="button" className="underline" onClick={() => { if (!curInput.error) void retryScenario(selected, curInput.input, baseline); }}>Yeniden dene</button>
                  </Alert>
                )}
                {view?.state === "unavailable" && <Alert tone="amber" role="status" title="Deneysel gösterge hesaplanamadı.">{assessment?.scenarioIndicator.methodTr ?? "Kirletici verisi bulunmadığından gösterge hesaplanamadı."}</Alert>}
                {view?.state === "eaqi" && (
                  <p className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="rounded-full px-3 py-0.5 font-bold" style={{ background: view.color, color: textOn(view.color) }}>Senaryo EU AQI {Math.round(view.eaqi)} · {view.labelTr}</span>
                    <span className="text-xs text-fg-mute">{assessment?.scenarioEaqiMethodTr}</span>
                  </p>
                )}
                {view?.state === "indicator" && assessment && (
                  <div className="space-y-2 rounded-lg border border-violet-signal/40 bg-violet-signal/5 p-3">
                    <p className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="rounded-full px-3 py-0.5 font-bold" style={{ background: view.color, color: textOn(view.color) }}>Senaryo: {view.value == null ? "—" : Math.round(view.value)}/100 · {view.levelTr}</span>
                      <Badge tone="violet">deneysel gösterge — AQI değil</Badge>
                    </p>
                    <p className="text-xs text-fg-soft">
                      Bu değer gerçek bir EU AQI değildir; sağlık riski veya tahmin de değildir. En yüksek bandı belirleyen kirletici: <strong>{view.worst ? POLLUTANT_NAMES[view.worst as Pollutant] ?? view.worst : "—"}</strong>.
                    </p>
                    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-fg-soft" aria-label="Kirletici bazında deneysel seviye">
                      {Object.entries(assessment.scenarioIndicator.pollutantLevels).map(([k, lv]) => (
                        <li key={k}>{POLLUTANT_NAMES[k as Pollutant] ?? k}: seviye {lv}/5</li>
                      ))}
                    </ul>
                    <p className="text-xs text-fg-mute"><strong className="text-fg-soft">Doğrulanmış senaryo EAQI&apos;si:</strong> hesaplanmadı. {assessment.scenarioEaqiMethodTr}</p>
                    <p className="text-[11px] text-fg-mute">{assessment.scenarioIndicator.methodTr}</p>
                    {baseline.pollutants == null && <p className="text-xs text-amber-signal">İlçenin canlı kirletici verisi alınamadığı için gösterge yalnızca girdiğiniz kirleticilerden hesaplandı.</p>}
                  </div>
                )}
              </section>

              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Hazır senaryolar (varsayımsal)</p>
                <div className="flex flex-wrap gap-2" role="group" aria-label="Hazır senaryolar">
                  {PRESETS.map((p) => (<Chip key={p.id} active={sim.preset === p.id} onClick={() => { setFormErr(null); applyPreset(p.id); }}>{p.label}</Chip>))}
                </div>
                <p className="mt-1 text-xs text-fg-mute">
                  {preset ? `${preset.descTr} ` : ""}Bu değerler gerçek ölçüm veya tahmin değil, varsayımdır. Seçtikten sonra tüm değerleri değiştirebilirsiniz.
                </p>
              </div>

              {reg.available && !reg.loading && !rc && <p className="text-xs text-amber-signal">{district.nameTr} için güncel hava/hava kalitesi verisi yok; başlangıç değerleri boş. Yalnızca girdiğiniz alanlar gönderilir.</p>}
              <p className="text-xs text-fg-mute">Başlangıç değerleri {district.nameTr} için canlı model verisidir (nem bilgisi ilçe bazında sağlanmaz).</p>
              <form noValidate className="space-y-4" onSubmit={(e) => { e.preventDefault(); const i = prepared(); if (i) void runLocal(selected, i); }}>
                <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Meteoroloji</legend><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{group("weather")}</div></fieldset>
                <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Kirleticiler (µg/m³, varsayım)</legend><p className="text-xs text-fg-mute">EU AQI&apos;ya PM2.5, PM10, NO₂, SO₂ ve O₃ girer; CO dahil değildir. Tek saatlik girdiler standart ortalama sürelerinin (PM: 24 saatlik, gazlar: saatlik) yerine geçemez; bu yüzden backend doğrulanmış AQI hesaplamaz, bunun yerine deneysel gösterge verir.</p><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{group("pollutant")}</div></fieldset>
                <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Kullanıcı varsayımları</legend><div className="grid gap-3 sm:grid-cols-2">{group("assumption")}</div>
                  <p className="text-xs text-fg-mute">Trafik yoğunluğu ve sanayi faaliyet seviyesi kullanıcı varsayımıdır; ölçüm veya tahmin değildir ve kirliliği hesaplamaz.</p></fieldset>
                <div>
                  <p className="mb-1 text-xs font-semibold text-fg-soft">Etkinlik türü (yapay zekâ analizi için)</p>
                  <div className="flex flex-wrap gap-2" role="group" aria-label="Senaryo etkinlik türü">
                    {ACTIVITIES.map((a) => (<Chip key={a.id} active={sim.activity === a.id} onClick={() => { setFormErr(null); setActivity(a.id); }}>{a.label}</Chip>))}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button type="submit" disabled={busy} className="rounded-lg bg-neon px-3.5 py-2 text-sm font-semibold text-ink-950 hover:bg-cyan-300 disabled:opacity-60">
                    {busy ? "Hesaplanıyor…" : "Simüle et (hava durumu)"}
                  </button>
                  <button type="button" disabled={sim.analysis.status === "loading"} onClick={() => { const i = prepared(); if (i) void analyzeScenario(districtRef, i, baseline); }}
                    className="rounded-lg bg-violet-signal/20 px-3.5 py-2 text-sm font-semibold text-violet-100 ring-1 ring-violet-signal/50 hover:bg-violet-signal/30 disabled:opacity-60">
                    {sim.analysis.status === "loading" ? "Analiz ediliyor…" : "Yapay zekâ ile senaryoyu analiz et"}
                  </button>
                  <Button onClick={() => { resetSimulation(); setFormErr(null); }}>Sıfırla</Button>
                </div>
                <p className="text-xs text-fg-mute">&ldquo;Simüle et&rdquo; seçili ilçenin hava durumu senaryosunu hesaplar (kıyafet, açık hava). Harita ise kirletici değişince otomatik güncellenir. Yapay zekâ analizi yalnızca &ldquo;Yapay zekâ ile senaryoyu analiz et&rdquo; düğmesiyle çalışır.</p>
              </form>
              {sim.cleared && <p role="status" className="text-xs text-amber-signal">Girdiler değişti: önceki simülasyon ve analiz sonuçları temizlendi. Yeni sonuç için yeniden çalıştırın.</p>}
              {err && <Alert tone="red" role="alert" title="Simülasyon çalışmadı.">{err}</Alert>}
              <AnalysisCards />
            </>
          )}

          {res && rs && (
            <div className="space-y-3 rounded-xl border border-violet-signal/40 bg-violet-signal/5 p-4" aria-live="polite">
              <p className="text-xs font-bold uppercase tracking-widest text-violet-signal">Simülasyon sonucu — {district.nameTr} — gerçek veri veya tahmin değildir</p>
              {usedFallback && <Alert tone="amber" role="status">Temel veri önbellekteki eski kayıttan geldi; güncel olmayabilir.</Alert>}
              <p className="text-xs text-fg-mute">{res.baseDataNoteTr}</p>
              <dl className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
                {([["Sıcaklık", v(res.effectiveWeather.temperature, "°C")], ["Hissedilen", res.effectiveWeather.apparentTemperature == null ? "hesaplanmadı" : v(res.effectiveWeather.apparentTemperature, "°C")], ["Rüzgâr", v(res.effectiveWeather.windSpeed, "km/sa")], ["Yağış", v(res.effectiveWeather.precipitation, "mm")]] as const).map(([k, val]) => (
                  <div key={k} className="rounded-lg bg-ink-800/70 p-2 ring-1 ring-line"><dt className="text-xs text-fg-mute">{k}</dt><dd className="font-bold tabular-nums">{val}</dd></div>
                ))}
              </dl>
              <div>
                <p className="text-xs font-semibold uppercase tracking-widest text-neon">Kıyafet (simüle)</p>
                {res.clothingTr.length ? <ul className="mt-1 list-disc pl-5 text-sm">{res.clothingTr.map((c, i) => (<li key={i}>{c}</li>))}</ul> : <p className="text-sm text-fg-mute">Öneri üretilemedi.</p>}
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-widest text-neon">Açık hava değerlendirmesi (simüle)</p>
                <p className="mt-1 flex flex-wrap items-center gap-2"><Badge tone={rs.tone}>{res.outdoorRatingTr || rs.labelTr}</Badge>{conflict && <Badge tone="orange">EEA ile çelişiyor olabilir</Badge>}</p>
                <ul className="mt-1 list-disc pl-5 text-xs text-fg-soft">{res.outdoorReasonsTr.map((r, i) => (<li key={i}>{r}</li>))}</ul>
                {conflict && catId && <p className="mt-1 text-xs text-orange-signal">EEA genel nüfus mesajı ({catId}): {EEA_ADVICE[catId].general.tr} Backend değerlendirmesi bundan daha kısıtlayıcıdır; bu fark backend ekibine bildirilmek üzere işaretlendi. Güvenlik garantisi değildir.</p>}
                {!conflict && <p className="mt-1 text-xs text-fg-mute">Bu değerlendirme sağlık açısından güvenli olduğunun garantisi değildir.</p>}
              </div>
              {res.pollutionScenario === null && (
                <Alert tone="amber" role="status" title="Kirlilik tahmini üretilmedi.">
                  {res.pollutionScenarioNoteTr} Trafik veya sanayi kaynaklı bir kirlilik değişimi gösterilmez.
                </Alert>
              )}
              <p className="text-xs text-fg-mute">Kaynak: {res.provenance.map((p) => `${p.source} (${p.origin})`).join("; ")}</p>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
