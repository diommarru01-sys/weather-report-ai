"use client";

import { useEffect, useRef, useState } from "react";
import type { AirPoint, Pollutant, Units } from "@/lib/contracts";
import { MetricCard } from "../ui";
import { displayUnit, pollutantTitle } from "../pollutantInfo";
import { PollutantInfoBody } from "../PollutantInfo";

const LABELS: Array<{ id: Pollutant; accent: string }> = [
  { id: "pm2_5", accent: "#f87171" },
  { id: "pm10", accent: "#fb923c" },
  { id: "no2", accent: "#22d3ee" },
  { id: "so2", accent: "#a78bfa" },
  { id: "co", accent: "#34d399" },
  { id: "o3", accent: "#fbbf24" },
];

export function PollutantCards({ current, units }: { current: AirPoint; units: Units }) {
  const [openId, setOpenId] = useState<Pollutant | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  // Escape closes (focus returns to the ⓘ button); a click/tap outside closes too.
  useEffect(() => {
    if (!openId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpenId(null);
        triggerRef.current?.focus();
      }
    };
    const onDown = (e: PointerEvent) => {
      const el = (e.target as Element | null)?.closest("[data-pollutant-cell]");
      if (!el || el.getAttribute("data-pollutant-cell") !== openId) setOpenId(null);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
  }, [openId]);

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {LABELS.map((l, idx) => {
        const v = current[l.id];
        const { name, symbol } = pollutantTitle(l.id);
        const open = openId === l.id;
        // Desktop: dialog opens beside/below its card, anchored so it stays inside the page.
        const side = `${idx % 3 === 2 ? "sm:right-0 sm:left-auto" : "sm:left-0"} ${idx < 3 ? "lg:left-0 lg:right-auto" : "lg:right-0 lg:left-auto"}`;
        return (
          <div key={l.id} data-pollutant-cell={l.id} className="relative [&>div:first-child]:h-full">
            <MetricCard
              reserveRight
              label={<>{name} <span className="normal-case tracking-normal text-fg-mute/80">({symbol})</span></>}
              accent={l.accent}
              value={v == null ? <span className="text-base font-semibold text-fg-mute">Veri mevcut değil</span> : v}
              unit={v == null ? undefined : displayUnit(units[l.id])}
            />
            <button
              type="button"
              aria-label={`${name} (${symbol}) hakkında bilgi`}
              aria-expanded={open}
              aria-haspopup="dialog"
              aria-controls={`pollutant-dialog-${l.id}`}
              onClick={(e) => {
                triggerRef.current = e.currentTarget;
                setOpenId(open ? null : l.id);
              }}
              className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-ink-700 text-sm font-bold text-neon ring-1 ring-line hover:bg-ink-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-neon"
            >
              ⓘ
            </button>
            {open && (
              <>
                <div className="fixed inset-0 z-[1040] bg-black/50 sm:hidden" aria-hidden onClick={() => setOpenId(null)} />
                <div
                  id={`pollutant-dialog-${l.id}`}
                  role="dialog"
                  aria-label={`${name} (${symbol}) bilgisi`}
                  className={`fixed inset-x-3 bottom-3 z-[1050] max-h-[80vh] overflow-y-auto rounded-2xl border border-neon/30 bg-ink-850 p-4 shadow-[0_12px_40px_rgba(0,0,0,.6)] sm:absolute sm:inset-x-auto sm:bottom-auto sm:top-full sm:mt-2 sm:max-h-none sm:w-[22rem] sm:overflow-visible ${side}`}
                >
                  <button
                    type="button"
                    autoFocus
                    aria-label="Bilgi penceresini kapat"
                    onClick={() => {
                      setOpenId(null);
                      triggerRef.current?.focus();
                    }}
                    className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-ink-700 text-xs text-fg-soft ring-1 ring-line hover:bg-ink-600"
                  >
                    ✕
                  </button>
                  <div className="pr-8">
                    <PollutantInfoBody id={l.id} withTitle />
                  </div>
                </div>
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}
