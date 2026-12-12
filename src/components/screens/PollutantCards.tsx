import type { AirPoint, Pollutant, Units } from "@/lib/contracts";
import { MetricCard } from "../ui";

const LABELS: Array<{ id: Pollutant; name: string; hint: string; accent: string }> = [
  { id: "pm2_5", name: "PM2.5", hint: "ince partikül", accent: "#f87171" },
  { id: "pm10", name: "PM10", hint: "kaba partikül", accent: "#fb923c" },
  { id: "no2", name: "NO₂", hint: "azot dioksit", accent: "#22d3ee" },
  { id: "so2", name: "SO₂", hint: "kükürt dioksit", accent: "#a78bfa" },
  { id: "co", name: "CO", hint: "karbon monoksit", accent: "#34d399" },
  { id: "o3", name: "O₃", hint: "ozon", accent: "#fbbf24" },
];

export function PollutantCards({ current, units }: { current: AirPoint; units: Units }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {LABELS.filter((l) => l.id !== "o3" || current.o3 != null).map((l) => {
        const v = current[l.id];
        return (
          <MetricCard
            key={l.id}
            label={l.name}
            accent={l.accent}
            value={v == null ? <span className="text-lg text-fg-mute">Veri yok</span> : v}
            unit={units[l.id]}
            sub={l.hint}
          />
        );
      })}
    </div>
  );
}
