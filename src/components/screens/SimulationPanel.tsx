"use client";

import { useState } from "react";
import type { LifestyleCurrent, OutdoorActivity } from "@/lib/contracts";
import { API_MODE } from "../api/client";
import { normalizeLifestyle } from "../api/normalize";
import { useLiveApi } from "../useLiveApi";
import { Alert, Badge, Button, Card, Chip } from "../ui";
import { conflictsWithEea, RATING_STYLE } from "../outdoorRating";
import { EEA_ADVICE } from "../healthEea";
import { FIELDS, analyzeScenario, buildInput, resetSimulation, runLocal, setActivity, setField, useSimulation, type Baseline, type NumKey } from "../simulationStore";
import { AnalysisCards } from "./AnalysisCards";

const ACTIVITIES: Array<{ id: OutdoorActivity; label: string }> = [
  { id: "default", label: "Günlük kullanım" }, { id: "walking", label: "Yürüyüş" }, { id: "running", label: "Koşu" }, { id: "cycling", label: "Bisiklet" },
];
const v = (x: number | null | undefined, unit: string) => (x == null ? "—" : `${Math.round(x * 10) / 10} ${unit}`);

/** Collapsible "what-if" panel. Weather only: the backend returns pollutionScenario = null, so no pollution is predicted. */
export function SimulationPanel() {
  const [open, setOpen] = useState(false);
  const [formErr, setFormErr] = useState<string | null>(null);
  const sim = useSimulation();
  const base = useLiveApi<LifestyleCurrent>(open ? "/api/lifestyle/current" : null, normalizeLifestyle);

  const ld = base.response?.data ?? null;
  const w = ld?.weather;
  const baseVal: Partial<Record<NumKey, number | null>> = { temperature: w?.temperature ?? null, windSpeed: w?.windSpeed ?? null, precipitation: w?.precipitation ?? null };
  const shown = (k: NumKey) => sim.raw[k] ?? (baseVal[k] != null ? String(baseVal[k]) : "");
  const baseline: Baseline = {
    dataTime: w?.time ?? null,
    weather: w ? { temperature: w.temperature, apparentTemperature: w.apparentTemperature, windSpeed: w.windSpeed, windDirection: w.windDirection, precipitation: w.precipitation } : null,
    eaqi: ld?.airQuality?.eaqi ?? null,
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

  const catId = base.response?.data?.eaqiCategoryId ?? null;
  const conflict = res ? conflictsWithEea(catId, res.outdoorRating, res.outdoorReasonsTr) : false;
  const rs = res ? RATING_STYLE[res.outdoorRating] : null;

  return (
    <Card>
      <button
        type="button"
        aria-expanded={open}
        aria-controls="sim-panel"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between gap-3 text-left"
      >
        <span>
          <span className="block text-base font-semibold text-fg">Senaryo simülasyonu: &ldquo;Hava şöyle olsaydı?&rdquo;</span>
          <span className="block text-xs text-fg-mute">Sıcaklık, rüzgâr ve yağışı değiştirip kıyafet ve açık hava değerlendirmesini görün</span>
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
                Sonuçlar gerçek ölçüm veya gerçek tahmin değildir; yalnızca girdiğiniz hava koşullarının kıyafet ve açık hava değerlendirmesine etkisini gösterir. Hava kalitesi (kirlilik) değerleri değiştirilmez.
              </Alert>
              {base.available && !base.loading && !w && <p className="text-xs text-amber-signal">Güncel hava durumu alınamadı; başlangıç değerleri boş. Yalnızca girdiğiniz alanlar gönderilir.</p>}
              <form noValidate className="grid gap-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); const i = prepared(); if (i) void runLocal(i); }}>
                {FIELDS.map((f) => (
                  <label key={f.key} className="block text-xs font-medium text-fg-soft">
                    {f.label}
                    <input
                      type="number"
                      inputMode="decimal"
                      min={f.min}
                      max={f.max}
                      step={f.step}
                      value={shown(f.key)}
                      onChange={(e) => setField(f.key, e.target.value)}
                      className="mt-1 w-full rounded-lg bg-ink-800 px-3 py-2 text-sm text-fg ring-1 ring-line focus:outline-none focus:ring-neon"
                    />
                    <span className="text-fg-mute">Aralık {f.min}…{f.max}{f.assumption ? " · yalnızca yapay zekâ analizine gönderilir" : ""}</span>
                  </label>
                ))}
                <div className="sm:col-span-3">
                  <p className="mb-1 text-xs font-medium text-fg-soft">Etkinlik türü (yapay zekâ analizi için)</p>
                  <div className="flex flex-wrap gap-2" role="group" aria-label="Senaryo etkinlik türü">
                    {ACTIVITIES.map((a) => (<Chip key={a.id} active={sim.activity === a.id} onClick={() => setActivity(a.id)}>{a.label}</Chip>))}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2 sm:col-span-3">
                  <button type="submit" disabled={busy} className="rounded-lg bg-neon px-3.5 py-2 text-sm font-semibold text-ink-950 hover:bg-cyan-300 disabled:opacity-60">
                    {busy ? "Hesaplanıyor…" : "Simüle et"}
                  </button>
                  <button
                    type="button"
                    disabled={sim.analysis.status === "loading"}
                    onClick={() => { const i = prepared(); if (i) void analyzeScenario(i, baseline); }}
                    className="rounded-lg bg-violet-signal/20 px-3.5 py-2 text-sm font-semibold text-violet-100 ring-1 ring-violet-signal/50 hover:bg-violet-signal/30 disabled:opacity-60"
                  >
                    {sim.analysis.status === "loading" ? "Analiz ediliyor…" : "Yapay zekâ ile senaryoyu analiz et"}
                  </button>
                  <Button onClick={() => { resetSimulation(); setFormErr(null); }}>Sıfırla</Button>
                </div>
              </form>
              <p className="text-xs text-fg-mute">Trafik ve sanayi katsayıları kullanıcı varsayımıdır; ölçüm veya tahmin değildir ve yerel simülasyonda kirliliği değiştirmez.</p>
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
