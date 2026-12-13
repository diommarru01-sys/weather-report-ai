"use client";

import { useState } from "react";
import type { LifestyleCurrent, OutdoorActivity } from "@/lib/contracts";
import { API_MODE } from "../api/client";
import { normalizeLifestyle } from "../api/normalize";
import { useLiveApi } from "../useLiveApi";
import { Alert, Badge, Button, Card, Chip } from "../ui";
import { conflictsWithEea, RATING_STYLE } from "../outdoorRating";
import { EEA_ADVICE } from "../healthEea";
import { POLLUTANT_INFO, INFO_SOURCES } from "../pollutantInfo";
import {
  FIELDS, PRESETS, analyzeScenario, applyPreset, buildInput, resetSimulation, runLocal, setActivity, setField, useSimulation,
  type Baseline, type FieldDef, type NumKey,
} from "../simulationStore";
import { AnalysisCards } from "./AnalysisCards";

const ACTIVITIES: Array<{ id: OutdoorActivity; label: string }> = [
  { id: "default", label: "Günlük kullanım" }, { id: "walking", label: "Yürüyüş" }, { id: "running", label: "Koşu" }, { id: "cycling", label: "Bisiklet" },
];
const v = (x: number | null | undefined, unit: string) => (x == null ? "—" : `${Math.round(x * 10) / 10} ${unit}`);

function Field({ f, value, baseValue, onChange }: { f: FieldDef; value: string; baseValue: number | null; onChange: (s: string) => void }) {
  const [info, setInfo] = useState(false);
  const pol = f.group === "pollutant" ? POLLUTANT_INFO[f.key as keyof typeof POLLUTANT_INFO] : null;
  const num = Number(value.replace(",", "."));
  const sliderVal = value !== "" && Number.isFinite(num) ? Math.min(Math.max(num, f.min), f.sliderMax) : (baseValue != null ? Math.min(baseValue, f.sliderMax) : f.min);
  const id = `sim-${f.key}`;
  return (
    <div className="rounded-xl border border-line bg-ink-800/50 p-3">
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-xs font-semibold text-fg">{f.label} <span className="font-normal text-fg-mute">({f.unit})</span></label>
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
      <p className="mt-1 text-[11px] text-fg-mute">Aralık {f.min}…{f.max} {f.unit}{baseValue != null ? ` · canlı model: ${Math.round(baseValue * 10) / 10}` : ""}{f.local ? "" : " · yalnızca yapay zekâ analizine gider"}</p>
      {pol && info && (
        <div id={`${id}-info`} className="mt-2 space-y-1.5 rounded-lg border border-neon/30 bg-ink-900/70 p-3 text-xs leading-relaxed text-fg-soft">
          <p><strong className="text-fg">Nedir?</strong> {pol.whatTr}</p>
          <p><strong className="text-fg">Olası kaynaklar:</strong> {pol.sourcesTr}</p>
          <p><strong className="text-fg">Sağlık etkisi:</strong> {pol.healthTr}</p>
          <p><strong className="text-fg">Hassas gruplar:</strong> {pol.sensitiveTr}</p>
          {pol.noteTr && <p className="text-amber-signal">{pol.noteTr}</p>}
          <p className="text-fg-mute">
            Genel bilgilendirmedir, tıbbi tavsiye değildir. Kaynaklar:{" "}
            {INFO_SOURCES.map((s, i) => (<span key={s.url}>{i > 0 && " · "}<a href={s.url} target="_blank" rel="noreferrer" className="text-neon underline">{s.label}</a></span>))}
          </p>
        </div>
      )}
    </div>
  );
}

/** Collapsible "what-if" panel: 13 manual inputs in one central store; sends only what the backend really returns. */
export function SimulationPanel() {
  const [open, setOpen] = useState(false);
  const [formErr, setFormErr] = useState<string | null>(null);
  const sim = useSimulation();
  const base = useLiveApi<LifestyleCurrent>(open ? "/api/lifestyle/current" : null, normalizeLifestyle);

  const ld = base.response?.data ?? null;
  const w = ld?.weather;
  const aq = ld?.airQuality;
  const baseVal: Partial<Record<NumKey, number | null>> = {
    temperature: w?.temperature ?? null, humidity: w?.humidity ?? null, windSpeed: w?.windSpeed ?? null, windDirection: w?.windDirection ?? null, precipitation: w?.precipitation ?? null,
    pm2_5: aq?.pm2_5 ?? null, pm10: aq?.pm10 ?? null, no2: aq?.no2 ?? null, so2: aq?.so2 ?? null, co: aq?.co ?? null, o3: aq?.o3 ?? null,
  };
  const shown = (k: NumKey) => sim.raw[k] ?? (baseVal[k] != null ? String(baseVal[k]) : "");
  const baseline: Baseline = {
    dataTime: w?.time ?? null,
    weather: w ? { temperature: w.temperature, apparentTemperature: w.apparentTemperature, windSpeed: w.windSpeed, windDirection: w.windDirection, precipitation: w.precipitation } : null,
    humidity: w?.humidity ?? null,
    pollutants: aq ? { pm2_5: aq.pm2_5, pm10: aq.pm10, no2: aq.no2, so2: aq.so2, co: aq.co, o3: aq.o3 } : null,
    eaqi: aq?.eaqi ?? null,
    eaqiCategoryId: ld?.eaqiCategoryId ?? null,
  };
  const prepared = () => {
    const { input, error } = buildInput(sim, baseVal);
    setFormErr(error);
    return error ? null : input;
  };
  const res = sim.local.data;
  const busy = sim.local.status === "loading";
  const err = formErr ?? sim.local.error;
  const usedFallback = !!sim.local.usedFallback;
  const preset = PRESETS.find((p) => p.id === sim.preset) ?? null;

  const catId = ld?.eaqiCategoryId ?? null;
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
                Girdiğiniz değerler varsayımdır; gerçek ölçüm veya gerçek tahmin değildir. Kirletici, trafik ve sanayi değerleri yalnızca yapay zekâ analizine bağlam olarak gönderilir; kirlilik tahmini üretmez.
              </Alert>

              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Hazır senaryolar (varsayımsal)</p>
                <div className="flex flex-wrap gap-2" role="group" aria-label="Hazır senaryolar">
                  {PRESETS.map((p) => (<Chip key={p.id} active={sim.preset === p.id} onClick={() => { setFormErr(null); applyPreset(p.id); }}>{p.label}</Chip>))}
                </div>
                <p className="mt-1 text-xs text-fg-mute">
                  {preset ? `${preset.descTr} ` : ""}Bu değerler gerçek ölçüm veya tahmin değil, varsayımdır. Seçtikten sonra tüm değerleri değiştirebilirsiniz.
                </p>
              </div>

              {base.available && !base.loading && !w && <p className="text-xs text-amber-signal">Güncel hava/hava kalitesi alınamadı; başlangıç değerleri boş. Yalnızca girdiğiniz alanlar gönderilir.</p>}
              <form noValidate className="space-y-4" onSubmit={(e) => { e.preventDefault(); const i = prepared(); if (i) void runLocal(i); }}>
                <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Meteoroloji</legend><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{group("weather")}</div></fieldset>
                <fieldset className="space-y-2"><legend className="mb-1 text-xs font-semibold uppercase tracking-widest text-neon">Kirleticiler (µg/m³, varsayım)</legend><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{group("pollutant")}</div></fieldset>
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
                  <button type="button" disabled={sim.analysis.status === "loading"} onClick={() => { const i = prepared(); if (i) void analyzeScenario(i, baseline); }}
                    className="rounded-lg bg-violet-signal/20 px-3.5 py-2 text-sm font-semibold text-violet-100 ring-1 ring-violet-signal/50 hover:bg-violet-signal/30 disabled:opacity-60">
                    {sim.analysis.status === "loading" ? "Analiz ediliyor…" : "Yapay zekâ ile senaryoyu analiz et"}
                  </button>
                  <Button onClick={() => { resetSimulation(); setFormErr(null); }}>Sıfırla</Button>
                </div>
                <p className="text-xs text-fg-mute">&ldquo;Simüle et&rdquo; yalnızca sıcaklık, rüzgâr hızı ve yağışı kullanır (backend&apos;in /api/simulation uç noktası bunları kabul eder). Diğer 10 değişken yalnızca yapay zekâ analizine gönderilir.</p>
              </form>
              {sim.cleared && <p role="status" className="text-xs text-amber-signal">Girdiler değişti: önceki simülasyon ve analiz sonuçları temizlendi. Yeni sonuç için yeniden çalıştırın.</p>}
              {err && <Alert tone="red" role="alert" title="Simülasyon çalışmadı.">{err}</Alert>}
              <AnalysisCards />
            </>
          )}

          {res && rs && (
            <div className="space-y-3 rounded-xl border border-violet-signal/40 bg-violet-signal/5 p-4" aria-live="polite">
              <p className="text-xs font-bold uppercase tracking-widest text-violet-signal">Simülasyon sonucu — gerçek veri veya tahmin değildir</p>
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
