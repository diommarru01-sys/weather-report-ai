import type { AirPoint, Pollutant, Units } from "@/lib/contracts";
import { MetricCard } from "../ui";
import { POLLUTANT_NAMES, displayUnit } from "../pollutantInfo";

const LABELS: Array<{ id: Pollutant; accent: string }> = [
  { id: "pm2_5", accent: "#f87171" },
  { id: "pm10", accent: "#fb923c" },
  { id: "no2", accent: "#22d3ee" },
  { id: "so2", accent: "#a78bfa" },
  { id: "co", accent: "#34d399" },
  { id: "o3", accent: "#fbbf24" },
];

export function PollutantCards({ current, units }: { current: AirPoint; units: Units }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {LABELS.map((l) => {
        const v = current[l.id];
        return (
          <MetricCard
            key={l.id}
            label={POLLUTANT_NAMES[l.id]}
            accent={l.accent}
            value={v == null ? <span className="text-base font-semibold text-fg-mute">Veri mevcut değil</span> : v}
            unit={v == null ? undefined : displayUnit(units[l.id])}
          />
        );
      })}
    </div>
  );
}
