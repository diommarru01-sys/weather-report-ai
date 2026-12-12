import { EAQI_CATEGORIES } from "@/lib/contracts";
import { categoryForIndex } from "../eaqi";

const CX = 130, CY = 120, R = 100, MAXV = 120;
const ang = (v: number) => Math.PI * (1 - Math.min(v, MAXV) / MAXV); // 180° → 0°
const pt = (v: number, r = R) => [CX + r * Math.cos(ang(v)), CY - r * Math.sin(ang(v))];

function arc(a: number, b: number) {
  const [x1, y1] = pt(a);
  const [x2, y2] = pt(b);
  return `M ${x1} ${y1} A ${R} ${R} 0 0 1 ${x2} ${y2}`;
}

/** Semicircular EU AQI gauge. Category name is always written next to the colour. */
export function AqiGauge({ eaqi }: { eaqi: number | null }) {
  const cat = categoryForIndex(eaqi);
  const color = cat?.color ?? "#475569";
  const [nx, ny] = eaqi == null ? [CX, CY] : pt(eaqi, R - 22);
  return (
    <div className="relative mx-auto w-full max-w-[22rem]" role="img" aria-label={`EU AQI ${eaqi ?? "veri yok"}, ${cat?.labelTr ?? "kategori yok"}`}>
      <svg viewBox="0 0 260 140" className="w-full">
        <path d={arc(0, MAXV)} stroke="#0f1f3d" strokeWidth={22} fill="none" strokeLinecap="round" />
        {EAQI_CATEGORIES.map((c) => (
          <path
            key={c.id}
            d={arc(c.min + 0.6, Math.min(c.max ?? MAXV, MAXV) - 0.6)}
            stroke={c.color}
            strokeWidth={14}
            fill="none"
            opacity={cat?.id === c.id ? 1 : 0.45}
          />
        ))}
        {eaqi != null && (
          <>
            <line x1={CX} y1={CY} x2={nx} y2={ny} stroke="#e8f0ff" strokeWidth={3} strokeLinecap="round" />
            <circle cx={CX} cy={CY} r={7} fill="#e8f0ff" />
            <circle cx={CX} cy={CY} r={3} fill={color} />
          </>
        )}
      </svg>
      <div className="-mt-1 text-center">
        <p className="text-6xl font-black leading-none tabular-nums" style={{ color, textShadow: `0 0 28px ${color}66` }}>
          {eaqi ?? "—"}
        </p>
      </div>
    </div>
  );
}
