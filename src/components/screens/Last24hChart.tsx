"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AirPoint } from "@/lib/contracts";

const hour = (iso: string) =>
  new Date(iso).toLocaleTimeString("tr-TR", {
    timeZone: "Europe/Istanbul",
    hour: "2-digit",
    minute: "2-digit",
  });

export function Last24hChart({ points }: { points: AirPoint[] }) {
  const data = points.map((p) => ({
    saat: hour(p.time),
    "PM2.5": p.pm2_5,
    PM10: p.pm10,
    "NO₂": p.no2,
  }));
  return (
    <div className="h-72 w-full" role="img" aria-label="Son 24 saatlik PM2.5, PM10 ve NO2 değerleri">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="saat" interval={3} tick={{ fontSize: 12 }} />
          <YAxis tick={{ fontSize: 12 }} unit=" µg" width={56} />
          <Tooltip />
          <Legend />
          {/* connectNulls=false: gaps in data stay visible, never drawn as zero. */}
          <Line type="monotone" dataKey="PM2.5" stroke="#dc2626" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
          <Line type="monotone" dataKey="PM10" stroke="#2563eb" strokeWidth={2} strokeDasharray="6 3" dot={false} connectNulls={false} isAnimationActive={false} />
          <Line type="monotone" dataKey="NO₂" stroke="#059669" strokeWidth={2} strokeDasharray="2 3" dot={false} connectNulls={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
