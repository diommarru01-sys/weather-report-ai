import type { AirPoint, Pollutant, Units } from "@/lib/contracts";

const LABELS: Array<{ id: Pollutant; name: string }> = [
  { id: "pm2_5", name: "PM2.5" },
  { id: "pm10", name: "PM10" },
  { id: "no2", name: "NO₂" },
  { id: "so2", name: "SO₂" },
  { id: "co", name: "CO" },
  { id: "o3", name: "O₃" },
];

export function PollutantCards({ current, units }: { current: AirPoint; units: Units }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {LABELS.filter((l) => l.id !== "o3" || current.o3 != null).map((l) => {
        const v = current[l.id];
        return (
          <div key={l.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-sm font-semibold text-slate-600">{l.name}</p>
            <p className="mt-1 text-2xl font-bold">
              {v == null ? <span className="text-slate-400">Veri yok</span> : v}
            </p>
            <p className="text-xs text-slate-500">{units[l.id]}</p>
          </div>
        );
      })}
    </div>
  );
}
