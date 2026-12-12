import { EAQI_CATEGORIES } from "@/lib/contracts";
import { categoryForIndex, textOn } from "../eaqi";

export function AqiGauge({ eaqi }: { eaqi: number | null }) {
  const cat = categoryForIndex(eaqi);
  const pct = eaqi == null ? 0 : Math.min(eaqi, 120) / 120;
  return (
    <section
      aria-label="Hava kalitesi indeksi"
      className="rounded-2xl p-6 text-center shadow-sm"
      style={{
        backgroundColor: cat?.color ?? "#e2e8f0",
        color: cat ? textOn(cat.color) : "#334155",
      }}
    >
      <p className="text-sm font-medium opacity-90">EU AQI (Avrupa Hava Kalitesi İndeksi)</p>
      <p className="mt-1 text-7xl font-bold leading-none">{eaqi ?? "—"}</p>
      <p className="mt-2 text-2xl font-semibold">{cat?.labelTr ?? "Veri yok"}</p>
      <div className="mx-auto mt-5 max-w-md">
        <div className="relative rounded-full bg-white p-1 shadow-inner"><div className="relative h-3 overflow-hidden rounded-full">
          <div className="flex h-full">
            {EAQI_CATEGORIES.map((c) => (
              <div
                key={c.id}
                className="h-full flex-1"
                style={{ backgroundColor: c.color, outline: "1px solid rgba(255,255,255,.6)" }}
                title={c.labelTr}
              />
            ))}
          </div>
          </div>
          {eaqi != null && (
            <div
              className="absolute top-0 h-5 w-1 rounded bg-slate-900 ring-2 ring-white"
              style={{ left: `calc(${pct * 100}% - 2px)` }}
            />
          )}
        </div>
        <div className="mt-1 flex justify-between text-[11px] opacity-90">
          {EAQI_CATEGORIES.map((c) => (
            <span key={c.id} className="flex-1">
              {c.labelTr}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
