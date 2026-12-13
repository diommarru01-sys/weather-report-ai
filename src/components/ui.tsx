import type { ReactNode } from "react";

/* Reusable design-system pieces. Dark "control room" look. */

export function Card({
  children,
  className = "",
  glow = false,
}: {
  children: ReactNode;
  className?: string;
  glow?: boolean;
}) {
  return (
    <section
      className={`print-card rounded-2xl border border-line bg-ink-850/80 p-4 shadow-[0_8px_30px_rgba(0,0,0,.35)] backdrop-blur sm:p-5 ${
        glow ? "ring-1 ring-neon/30 shadow-[0_0_40px_rgba(34,211,238,.12)]" : ""
      } ${className}`}
    >
      {children}
    </section>
  );
}

export function SectionHeader({
  title,
  hint,
  right,
}: {
  title: string;
  hint?: string;
  right?: ReactNode;
}) {
  return (
    <header className="mb-3 flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 className="text-base font-semibold tracking-tight text-fg">{title}</h2>
        {hint && <p className="text-xs text-fg-mute">{hint}</p>}
      </div>
      {right}
    </header>
  );
}

export type Tone = "neutral" | "cyan" | "green" | "amber" | "orange" | "red" | "violet";

const TONES: Record<Tone, string> = {
  neutral: "bg-ink-700 text-fg-soft ring-line",
  cyan: "bg-neon/10 text-neon ring-neon/30",
  green: "bg-mint/10 text-mint ring-mint/30",
  amber: "bg-amber-signal/10 text-amber-signal ring-amber-signal/30",
  orange: "bg-orange-signal/10 text-orange-signal ring-orange-signal/30",
  red: "bg-red-signal/10 text-red-signal ring-red-signal/30",
  violet: "bg-violet-signal/10 text-violet-signal ring-violet-signal/30",
};

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: Tone }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function Alert({
  tone = "amber",
  title,
  children,
  role = "note",
}: {
  tone?: "amber" | "red" | "cyan" | "violet";
  title?: string;
  children: ReactNode;
  role?: "note" | "status" | "alert";
}) {
  const t = {
    amber: "border-amber-signal/40 bg-amber-signal/5 text-amber-100",
    red: "border-red-signal/50 bg-red-signal/10 text-red-100",
    cyan: "border-neon/30 bg-neon/5 text-cyan-100",
    violet: "border-violet-signal/40 bg-violet-signal/10 text-violet-100",
  }[tone];
  return (
    <div role={role} className={`rounded-xl border px-4 py-2.5 text-sm ${t}`}>
      {title && <strong className="mr-1.5">{title}</strong>}
      {children}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  unit,
  accent,
  sub,
  reserveRight = false,
}: {
  label: ReactNode;
  /** Leave room in the top-right corner (e.g. for an ⓘ button). */
  reserveRight?: boolean;
  value: ReactNode;
  unit?: string;
  accent?: string;
  sub?: ReactNode;
}) {
  return (
    <div className="print-card relative overflow-hidden rounded-xl border border-line bg-ink-800/70 p-4">
      <span className="absolute inset-x-0 top-0 h-0.5" style={{ background: accent ?? "#22d3ee" }} aria-hidden />
      <p className={`text-xs font-medium uppercase tracking-wider text-fg-mute ${reserveRight ? "pr-8" : ""}`}>{label}</p>
      <p className="mt-1 text-3xl font-bold tabular-nums text-fg">{value}</p>
      {unit && <p className="text-xs text-fg-mute">{unit}</p>}
      {sub && <div className="mt-1 text-xs text-fg-soft">{sub}</div>}
    </div>
  );
}

export function Button({
  children,
  onClick,
  variant = "ghost",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "ghost";
}) {
  return (
    <button
      onClick={onClick}
      className={`rounded-lg px-3.5 py-2 text-sm font-semibold transition ${
        variant === "primary"
          ? "bg-neon text-ink-950 hover:bg-cyan-300"
          : "bg-ink-800 text-fg ring-1 ring-line hover:bg-ink-700"
      }`}
    >
      {children}
    </button>
  );
}

export function Chip({
  children,
  active,
  onClick,
  color,
}: {
  children: ReactNode;
  active?: boolean;
  onClick?: () => void;
  color?: string;
}) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-medium ring-1 transition ${
        active ? "bg-ink-700 text-fg ring-neon" : "bg-ink-800 text-fg-soft ring-line hover:bg-ink-700"
      }`}
    >
      {color && <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} aria-hidden />}
      {children}
    </button>
  );
}

export function Legend({ items }: { items: Array<{ color: string; label: string; dashed?: boolean }> }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-fg-soft">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5">
          <span
            className="inline-block h-2.5 w-5 rounded-sm"
            style={
              i.dashed
                ? { border: `2px dashed ${i.color}`, background: "transparent" }
                : { background: i.color }
            }
            aria-hidden
          />
          {i.label}
        </li>
      ))}
    </ul>
  );
}

export function ChartBox({ children, h = "h-72", label }: { children: ReactNode; h?: string; label: string }) {
  return (
    <div className={`${h} w-full rounded-xl border border-line bg-ink-900/60 p-2`} role="img" aria-label={label}>
      {children}
    </div>
  );
}

/** Shared dark styling for Recharts axes/tooltips. */
export const chartStyle = {
  grid: "#1d3357",
  tick: { fontSize: 11, fill: "#7f93b5" },
  tooltip: {
    contentStyle: { background: "#0f1f3d", border: "1px solid #1d3357", borderRadius: 8, color: "#e8f0ff" },
    labelStyle: { color: "#b6c5e0" },
  },
};
