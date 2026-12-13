"use client";

import type { Pollutant } from "@/lib/contracts";
import { INFO_SOURCES, POLLUTANT_INFO, pollutantTitle } from "./pollutantInfo";

/**
 * Shared explanation body (Turkish name + symbol, what / sources / health / sensitive groups / official links).
 * Used by the Today cards' ⓘ dialog AND the simulation panel, so the text lives only in pollutantInfo.ts.
 * It describes GENERAL properties of the pollutant — it says nothing about the risk of the current concentration.
 */
export function PollutantInfoBody({ id, withTitle = false }: { id: Pollutant; withTitle?: boolean }) {
  const info = POLLUTANT_INFO[id];
  const { name, symbol } = pollutantTitle(id);
  const row = (q: string, a: string) => (
    <div>
      <h4 className="text-xs font-semibold text-fg">{q}</h4>
      <p className="mt-0.5 text-xs leading-relaxed text-fg-soft">{a}</p>
    </div>
  );
  return (
    <div className="space-y-2.5">
      {withTitle && (
        <p className="text-base font-bold text-fg">
          {name} <span className="text-sm font-medium text-fg-mute">({symbol})</span>
        </p>
      )}
      {row("Bu kirletici nedir?", info.whatTr)}
      {row("Nereden kaynaklanabilir?", info.sourcesTr)}
      {row("Bana ne gibi zararları olabilir?", info.healthTr)}
      {row("Kimler daha hassastır?", info.sensitiveTr)}
      {info.noteTr && <p className="text-xs text-amber-signal">{info.noteTr}</p>}
      <p className="rounded-lg bg-ink-800/80 p-2 text-[11px] leading-relaxed text-fg-mute ring-1 ring-line">
        Bu bilgi kirleticinin <strong className="text-fg-soft">genel</strong> etkilerini anlatır; şu anki değerin oluşturduğu riski göstermez. Güncel durum için EU AQI ve “Sağlık” sekmesine bakın.
        Genel bilgilendirmedir, tıbbi tavsiye değildir.
      </p>
      <p className="text-[11px] text-fg-mute">
        Resmî kaynaklar:{" "}
        {INFO_SOURCES.map((s, i) => (
          <span key={s.url}>
            {i > 0 && " · "}
            <a href={s.url} target="_blank" rel="noreferrer" className="text-neon underline">{s.label}</a>
          </span>
        ))}
      </p>
    </div>
  );
}
