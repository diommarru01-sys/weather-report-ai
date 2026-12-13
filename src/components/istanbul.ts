/** Europe/Istanbul calendar helpers (Karabük). */
const DAY = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Istanbul", year: "numeric", month: "2-digit", day: "2-digit" });

/** YYYY-MM-DD in Istanbul for the given instant. */
export const istanbulDate = (d: Date = new Date()): string => DAY.format(d);

/** Shift a YYYY-MM-DD date by whole days (calendar arithmetic in UTC, so no DST drift). */
export function shiftDate(date: string, days: number): string {
  const [y, m, d] = date.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
}

export const HOUR_MS = 3_600_000;
