"use client";

import { useState } from "react";
import { Screen1 } from "@/components/screens/Screen1";
import { Screen2 } from "@/components/screens/Screen2";
import { Screen6 } from "@/components/screens/Screen6";
import { Screen3 } from "@/components/screens/Screen3";
import { Screen4 } from "@/components/screens/Screen4";
import { Screen5 } from "@/components/screens/Screen5";

const TABS = [
  { id: "now", label: "Bugün", title: "Bugün Karabük'te hava nasıl?" },
  { id: "sources", label: "Kaynak", title: "Kirlilik nereden geliyor?" },
  { id: "priorities", label: "Öncelik", title: "Önce nereye bakılmalı?" },
  { id: "health", label: "Sağlık", title: "Kimler dikkat etmeli?" },
  { id: "forecast", label: "Yarın", title: "Yarın nasıl olacak?" },
  { id: "report", label: "Belediye", title: "Belediye için öneriler" },
] as const;

export default function Home() {
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("now");
  const active = TABS.find((t) => t.id === tab)!;

  return (
    <div className="mx-auto w-full max-w-5xl flex-1 px-4 pb-10">
      <header className="py-5">
        <h1 className="text-2xl font-bold">NEFES AI</h1>
        <p className="text-sm text-slate-600">Karabük hava kalitesi karar destek sistemi</p>
      </header>

      <nav aria-label="Ekranlar" className="sticky top-0 z-[1000] -mx-4 mb-4 overflow-x-auto bg-slate-50/95 px-4 py-2 backdrop-blur">
        <ul className="flex gap-2">
          {TABS.map((t) => (
            <li key={t.id}>
              <button
                onClick={() => setTab(t.id)}
                aria-current={t.id === tab ? "page" : undefined}
                className={`whitespace-nowrap rounded-full px-4 py-2 text-sm font-medium ${
                  t.id === tab ? "bg-slate-900 text-white" : "bg-white text-slate-700 ring-1 ring-slate-300"
                }`}
              >
                {t.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <main>
        <h2 className="mb-3 text-xl font-semibold">{active.title}</h2>
        {tab === "now" ? (
          <Screen1 />
        ) : tab === "sources" ? (
          <Screen2 />
        ) : tab === "report" ? (
          <Screen6 />
        ) : tab === "priorities" ? (
          <Screen3 />
        ) : tab === "health" ? (
          <Screen4 />
        ) : (
          <Screen5 />
        )}
      </main>

      <footer className="mt-10 border-t border-slate-200 pt-4 text-xs text-slate-500">
        Bu sistem tıbbi tavsiye vermez; kaynak analizleri deneysel hipotezlerdir.
      </footer>
    </div>
  );
}
