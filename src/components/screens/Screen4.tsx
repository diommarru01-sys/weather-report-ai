"use client";

import { useState } from "react";
import { EAQI_CATEGORIES, type EaqiCategoryId } from "@/lib/contracts";
import { useApi } from "../useApi";
import { DataKindBadge, ErrorBox, Loading, SampleBanner } from "../Banners";
import { categoryForIndex, textOn } from "../eaqi";
import { EEA_ADVICE, EEA_URL, GROUPS } from "../healthEea";
import { Alert, Badge, Card, SectionHeader } from "../ui";

export function Screen4() {
  const air = useApi("/api/air/current");
  const [override, setOverride] = useState<EaqiCategoryId | null>(null);
  if (air.loading) return <Loading label="Güncel AQI alınıyor…" />;

  const d = air.response?.data;
  const current = d ? categoryForIndex(d.current.eaqi) : null;
  const selectedId: EaqiCategoryId | null = override ?? current?.id ?? null;
  const selected = selectedId ? EAQI_CATEGORIES.find((c) => c.id === selectedId)! : null;
  const advice = selectedId ? EEA_ADVICE[selectedId] : null;

  return (
    <div className="space-y-5">
      {air.isSample && <SampleBanner />}
      <Alert tone="red" title="Tıbbi tavsiye değildir.">
        Bu bilgiler Avrupa Çevre Ajansı&apos;nın (EEA) genel hava kalitesi mesajlarıdır; kişiye özel değildir. Sağlık durumunuz için doktorunuza danışın.
      </Alert>

      {!d && air.error && (
        <ErrorBox onRetry={air.retry} hint="Güncel AQI alınamadığı için bir kategori otomatik seçilmedi. Aşağıdan elle bir kategori seçerek EEA mesajlarını görebilirsiniz.">
          {air.error}
        </ErrorBox>
      )}

      <Card glow>
        <SectionHeader
          title="Hava kalitesi kategorisi → EEA sağlık mesajı"
          hint={
            override
              ? "Seçtiğiniz kategori gösteriliyor (güncel durum değil)."
              : d
                ? `Güncel kategori Bugün ekranıyla aynı veriden alınır: EU AQI ${d.current.eaqi ?? "—"} (${current?.labelTr ?? "bilinmiyor"}).`
                : "Bir kategori seçin."
          }
          right={d ? <DataKindBadge isSample={air.isSample} origin={d.provenance[0]?.origin} /> : undefined}
        />
        {override && d && (
          <button onClick={() => setOverride(null)} className="mb-3 text-xs font-semibold text-neon underline">
            Güncel kategoriye dön ({current?.labelTr ?? "—"})
          </button>
        )}
        <div role="group" aria-label="Hava kalitesi kategorisi seç" className="grid grid-cols-3 gap-2 sm:grid-cols-6">
          {EAQI_CATEGORIES.map((c) => {
            const on = c.id === selectedId;
            const isCurrent = c.id === current?.id;
            return (
              <button
                key={c.id}
                onClick={() => setOverride(c.id)}
                aria-pressed={on}
                className={`rounded-xl px-2 py-3 text-sm font-bold transition ${on ? "scale-105 ring-2 ring-white" : "opacity-60 hover:opacity-100"}`}
                style={{ background: c.color, color: textOn(c.color) }}
              >
                {c.labelTr}
                <span className="block text-[10px] font-medium opacity-80">
                  {c.min}–{c.max ?? "+"}
                </span>
                {isCurrent && <span className="block text-[10px] font-semibold">şu an</span>}
              </button>
            );
          })}
        </div>
      </Card>

      {!advice || !selected ? (
        <p className="rounded-xl bg-ink-800 p-6 text-center text-sm text-fg-soft">Mesajları görmek için bir hava kalitesi kategorisi seçin.</p>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            {([["Genel nüfus", advice.general, "general"], ["Hassas gruplar", advice.sensitive, "sensitive"]] as const).map(([title, m]) => (
              <article key={title} className="print-card relative overflow-hidden rounded-2xl border border-line bg-ink-850/80 p-5">
                <span className="absolute inset-x-0 top-0 h-1" style={{ background: selected.color }} aria-hidden />
                <div className="flex items-center gap-2">
                  <h3 className="font-semibold">{title}</h3>
                  <span className="ml-auto rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ background: selected.color, color: textOn(selected.color) }}>
                    {selected.labelTr}
                  </span>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-fg">{m.tr}</p>
                <p className="mt-2 border-t border-line pt-2 text-xs italic text-fg-mute">EEA (özgün): “{m.en}”</p>
              </article>
            ))}
          </div>

          <div>
            <SectionHeader title="Risk grupları" hint="EEA yalnızca iki hedef kitle için mesaj yayımlar; gruplar bu ikisine eşlenir" />
            <div className="grid gap-3 sm:grid-cols-2">
              {GROUPS.map((g) => {
                const msg = g.audience ? advice[g.audience] : null;
                return (
                  <article key={g.id} className="print-card rounded-2xl border border-line bg-ink-850/80 p-5">
                    <h3 className="flex items-center gap-3 text-lg font-semibold">
                      <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-ink-700 text-2xl" aria-hidden>
                        {g.icon}
                      </span>
                      {g.label}
                      {msg ? <Badge tone="cyan">EEA hassas grup mesajı</Badge> : <Badge tone="amber">resmî metin doğrulanamadı</Badge>}
                    </h3>
                    {msg ? (
                      <p className="mt-3 text-sm leading-relaxed text-fg-soft">{msg.tr}</p>
                    ) : (
                      <p className="mt-3 text-sm leading-relaxed text-fg-mute">
                        Bu grup için kategoriye özel bir EEA metni doğrulanamadığı için mesaj yayımlanmadı. Genel nüfus mesajı herkes için yukarıda yer alıyor.
                      </p>
                    )}
                    <p className="mt-2 text-xs text-fg-mute">{g.scopeTr}</p>
                  </article>
                );
              })}
            </div>
          </div>
        </>
      )}

      <Card>
        <SectionHeader title="Kaynak ve doğrulama" />
        <ul className="space-y-1.5 text-sm text-fg-soft">
          <li>
            <a className="text-neon underline" href={EEA_URL} target="_blank" rel="noreferrer">
              EEA — European Air Quality Index, “Health messages” ↗
            </a>
          </li>
          <li className="text-xs text-fg-mute">Mesajlar bu sayfadan alınmıştır; Türkçe metinler bu projenin çevirisidir, resmî Türkçe metin değildir. Doğrulanamayan metinler yayımlanmamıştır.</li>
        </ul>
      </Card>
    </div>
  );
}
