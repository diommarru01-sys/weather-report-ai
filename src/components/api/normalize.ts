import type { AirPoint } from "@/lib/contracts";
import type { CurrentAir } from "./types";

const HAS_OFFSET = /(Z|[+-]\d{2}:\d{2})$/;
/** Contract requires ISO timestamps WITH offset. Open-Meteo local times come without one. */
const withOffset = (t: string) => `${t}+03:00`;

export class InvalidShape extends Error {}

/**
 * Validate the minimum shape the Today screen needs and repair timestamps.
 * Throws InvalidShape (shown as a data error) rather than guessing missing structure.
 */
export function normalizeCurrentAir(raw: CurrentAir): CurrentAir {
  if (!raw || !raw.current || !Array.isArray(raw.last24h) || !Array.isArray(raw.provenance) || !raw.units || !raw.quality || !raw.location)
    throw new InvalidShape("Sunucudan gelen veri beklenen yapıda değil.");

  let repaired = false;
  const fix = (p: AirPoint): AirPoint => {
    if (HAS_OFFSET.test(p.time)) return p;
    repaired = true;
    return { ...p, time: withOffset(p.time) };
  };
  const current = fix(raw.current);
  const last24h = raw.last24h.map(fix);
  const quality = repaired
    ? { ...raw.quality, warnings: [...raw.quality.warnings, "Zaman damgalarında saat dilimi ofseti yoktu; Europe/Istanbul (+03:00) varsayıldı."] }
    : raw.quality;
  return { ...raw, current, last24h, quality };
}
