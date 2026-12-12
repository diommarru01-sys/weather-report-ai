"use client";

import { useState } from "react";
import { useApi } from "@/components/useApi";
import { formatTime } from "@/components/Banners";
import { Screen1 } from "@/components/screens/Screen1";
import { Screen2 } from "@/components/screens/Screen2";
import { Screen3 } from "@/components/screens/Screen3";
import { Screen4 } from "@/components/screens/Screen4";
import { Screen5 } from "@/components/screens/Screen5";
import { Screen6 } from "@/components/screens/Screen6";

const TABS = [
  { id: "now", label: "Bugün", icon: "◉", title: "Bugün Karabük'te hava nasıl?" },
  { id: "sources", label: "Kaynak", icon: "◈", title: "Kirlilik nereden geliyor?" },
  { id: "priorities", label: "Öncelik", icon: "▲", title: "Önce nereye bakılmalı?" },
  { id: "health", label: "Sağlık", icon: "♥", title: "Kimler dikkat etmeli?" },
  { id: "forecast", label: "Yarın", icon: "◔", title: "Yarın nasıl olacak?" },
  { id: "report", label: "Belediye", icon: "▤", title: "Belediye için öneriler" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export default function Home() {
  const [tab, setTab] = useState<TabId>("now");
  const active = TABS.find((t) => t.id === tab)!;
    // Same shared snapshot every screen reads (see useApi cache).
  const { response, isSample: airIsSample, error: airError, loading: airLoading } = useApi("/api/air/current");
  const snapshotTime = response?.data?.provenance[0]?.fetchedAt;

  return (
    <div className="mx-auto w-full max-w-6xl flex-1 px-4 pb-12">
      <header className="no-print flex flex-wrap items-center gap-4 py-6">
        <div
          className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-neon to-mint text-xl font-black text-ink-950 shadow-[0_0_30px_rgba(34,211,238,.35)]"
          aria-hidden
        >
          N
        </div>
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
            NEFES <span className="text-neon">AI</span>
          </h1>
          <p className="text-sm text-fg-soft">Karabük hava kalitesi karar destek sistemi</p>
        </div>
        <div className="ml-auto flex items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-2 rounded-full bg-ink-800 px-3 py-1.5 ring-1 ring-line">
            <span className={`h-2 w-2 rounded-full ${airIsSample || airError ? "bg-amber-signal" : "bg-mint"}`} aria-hidden />
            {airIsSample ? "Örnek (sentetik) veri" : airLoading ? "Backend'e bağlanılıyor…" : airError ? "Backend bağlantısı yok" : "Bugün: canlı model verisi · diğer ekranlar: örnek"}
          </span>
          {snapshotTime && (
            <span className="rounded-full bg-ink-800 px-3 py-1.5 text-fg-soft ring-1 ring-line">
              Veri anı: {formatTime(snapshotTime)}
            </span>
          )}
        </div>
      </header>

      <nav aria-label="Ekranlar" className="no-print sticky top-0 z-[1100] -mx-4 mb-6 overflow-x-auto bg-ink-950 px-4 py-2 shadow-[0_8px_16px_rgba(4,10,24,.9)]">
        <ul className="flex gap-1 rounded-2xl bg-ink-850/80 p-1 ring-1 ring-line sm:inline-flex">
          {TABS.map((t, i) => (
            <li key={t.id}>
              <button
                onClick={() => setTab(t.id)}
                aria-current={t.id === tab ? "page" : undefined}
                className={`flex items-center gap-2 whitespace-nowrap rounded-xl px-4 py-2 text-sm font-semibold transition ${
                  t.id === tab
                    ? "bg-gradient-to-r from-neon/90 to-mint/90 text-ink-950 shadow-[0_0_20px_rgba(34,211,238,.3)]"
                    : "text-fg-soft hover:bg-ink-700 hover:text-fg"
                }`}
              >
                <span className="text-xs opacity-70" aria-hidden>{i + 1}</span>
                <span aria-hidden>{t.icon}</span>
                {t.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <main>
        <h2 className="mb-4 text-xl font-bold tracking-tight sm:text-2xl">{active.title}</h2>
        {tab === "now" && <Screen1 />}
        {tab === "sources" && <Screen2 />}
        {tab === "priorities" && <Screen3 />}
        {tab === "health" && <Screen4 />}
        {tab === "forecast" && <Screen5 />}
        {tab === "report" && <Screen6 />}
      </main>

      <footer className="no-print mt-12 border-t border-line pt-4 text-xs text-fg-mute">
        NEFES AI bir karar destek prototipidir. Tıbbi tavsiye vermez; kaynak analizleri deneysel hipotezlerdir.
      </footer>
    </div>
  );
}
