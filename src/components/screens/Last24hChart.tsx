"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { AirPoint } from "@/lib/contracts";
import { ChartBox, Legend, chartStyle } from "../ui";

const hour = (iso: string) =>
  new Date(iso).toLocaleTimeString("tr-TR", { timeZone: "Europe/Istanbul", hour: "2-digit", minute: "2-digit" });

const SERIES = [
  { key: "PM2.5", color: "#f87171", dash: undefined },
  { key: "PM10", color: "#fb923c", dash: "6 3" },
  { key: "NO₂", color: "#22d3ee", dash: "2 3" },
] as const;

export function Last24hChart({ points }: { points: AirPoint[] }) {
  const data = points.map((p) => ({ saat: hour(p.time), "PM2.5": p.pm2_5, PM10: p.pm10, "NO₂": p.no2 }));
  return (
    <div className="space-y-2">
      <ChartBox label="Son 24 saatlik PM2.5, PM10 ve NO2 değerleri">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={chartStyle.grid} />
            <XAxis dataKey="saat" interval={3} tick={chartStyle.tick} stroke={chartStyle.grid} />
            <YAxis tick={chartStyle.tick} stroke={chartStyle.grid} width={44} />
            <Tooltip {...chartStyle.tooltip} />
            {/* connectNulls=false: gaps stay visible, never drawn as zero. */}
            {SERIES.map((s) => (
              <Line key={s.key} dataKey={s.key} stroke={s.color} strokeWidth={2.5} strokeDasharray={s.dash} dot={false} connectNulls={false} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </ChartBox>
      <Legend items={SERIES.map((s) => ({ color: s.color, label: `${s.key} (µg/m³)`, dashed: !!s.dash }))} />
    </div>
  );
}
