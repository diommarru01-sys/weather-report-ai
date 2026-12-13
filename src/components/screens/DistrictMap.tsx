"use client";

import { useEffect } from "react";
import L from "leaflet";
import type { GeoJsonObject } from "geojson";
import { GeoJSON, MapContainer, TileLayer, useMap } from "react-leaflet";
import type { DistrictId, RegionData } from "@/lib/contracts";
import districts from "@/data/karabuk-districts.geo.json";
import { NO_DATA_COLOR, regionColor } from "../regions";
import type { ScenarioView } from "../scenario";

type Props = {
  byId: Partial<Record<DistrictId, RegionData>>;
  selectedId: DistrictId | null;
  onSelect: (id: DistrictId) => void;
  /**
   * Simulation overlay per district (backend scenario assessment). "eaqi": validated scenario EAQI in the EU AQI colours;
   * "indicator": EXPERIMENTAL level on its own indigo scale, labelled "Senaryo: N/100" (never "AQI");
   * "loading"/"error"/"unavailable": neutral fill — the live AQI is NOT shown as a scenario result.
   * Districts without an entry keep their live colour and value.
   */
  scenario?: Partial<Record<DistrictId, ScenarioView>>;
  /** "live": thick selection frame (unchanged). "simulation": thin selection frame only. */
  variant?: "live" | "simulation";
  heightClass?: string;
  /** Pixel padding used when fitting the province (default 8). */
  fitPadding?: number;
};

type Feat = { properties: { id: DistrictId; nameTr: string } };
const allBounds = L.geoJSON(districts as unknown as GeoJsonObject).getBounds();

/** Keeps the whole province in view, also after container resizes (mobile rotation, tab switches). */
function FitProvince({ padding }: { padding: number }) {
  const map = useMap();
  useEffect(() => {
    const fit = () => {
      map.invalidateSize();
      map.fitBounds(allBounds, { padding: [padding, padding] });
    };
    fit();
    // The container may still be laying out when it mounts (panel just opened): re-fit once it has settled.
    const t = window.setTimeout(fit, 250);
    const ro = new ResizeObserver(fit);
    ro.observe(map.getContainer());
    return () => {
      window.clearTimeout(t);
      ro.disconnect();
    };
  }, [map, padding]);
  return null;
}

const PENDING_FILL = "#8b7fd8";

/**
 * Reusable Karabük district map (Leaflet + OSM). Districts come from the licensed GeoJSON in src/data;
 * colours are the shared EU AQI standard applied to regional MODEL data (grey = no data).
 */
export default function DistrictMap({ byId, selectedId, onSelect, scenario, variant = "live", heightClass = "h-80 sm:h-[28rem]", fitPadding = 8 }: Props) {
  return (
    <MapContainer
      bounds={allBounds}
      boundsOptions={{ padding: [fitPadding, fitPadding] }}
      zoomSnap={variant === "simulation" ? 0.25 : 1}
      scrollWheelZoom={false}
      className={`nefes-map w-full rounded-xl ${heightClass}`}
    >
      <FitProvince padding={fitPadding} />
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · İlçe sınırları © OpenStreetMap katkıcıları (ODbL), geoBoundaries aracılığıyla'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {(districts.features as unknown as Array<Feat & GeoJsonObject>).map((f) => {
        const id = f.properties.id;
        const r = byId[id];
        const sc = scenario?.[id];
        const liveColor = regionColor(r);
        const scColor = !sc ? liveColor : sc.state === "eaqi" || sc.state === "indicator" ? sc.color : sc.state === "loading" ? PENDING_FILL : NO_DATA_COLOR;
        const color = scColor;
        const noData = !sc && liveColor === NO_DATA_COLOR;
        const selected = selectedId === id;
        const eaqi = r?.current?.eaqi;
        const name = f.properties.nameTr;
        const label = !sc
          ? `<strong>${name}</strong><br>${noData || eaqi == null ? "Veri yok" : `AQI ${Math.round(eaqi)}`}`
          : sc.state === "eaqi"
            ? `<strong>${name}</strong><br>Senaryo AQI ${Math.round(sc.eaqi)}`
            : sc.state === "indicator"
              ? `<strong>${name}</strong><br>Senaryo: ${sc.value == null ? "—" : Math.round(sc.value)}/100<br><small>deneysel, AQI değil</small>`
              : sc.state === "loading"
                ? `<strong>${name}</strong><br><small>Senaryo<br>hesaplanıyor…</small>`
                : `<strong>${name}</strong><br><small>Senaryo<br>alınamadı</small>`;
        const sig = `${id}|${color}|${selected}|${variant}|${label}`;
        return (
          <GeoJSON
            key={sig}
            data={f as unknown as GeoJsonObject}
            style={() => ({
              color: selected ? "#22d3ee" : "#e8f0ff",
              weight: selected ? (variant === "simulation" ? 2.5 : 4) : 1.5,
              fillColor: color,
              fillOpacity: noData || (sc && (sc.state === "error" || sc.state === "unavailable")) ? 0.25 : sc ? (sc.state === "loading" ? 0.35 : 0.7) : 0.45,
            })}
            onEachFeature={(_, layer) => {
              layer.bindTooltip(label, { permanent: true, direction: "center", className: "nefes-district-label" });
              layer.on("click", () => onSelect(id));
            }}
          />
        );
      })}
    </MapContainer>
  );
}
