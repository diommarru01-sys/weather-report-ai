"use client";

import { useEffect } from "react";
import L from "leaflet";
import type { GeoJsonObject } from "geojson";
import { GeoJSON, MapContainer, TileLayer, useMap } from "react-leaflet";
import type { DistrictId, RegionData } from "@/lib/contracts";
import districts from "@/data/karabuk-districts.geo.json";
import { NO_DATA_COLOR, regionColor } from "../regions";

type Props = {
  byId: Partial<Record<DistrictId, RegionData>>;
  selectedId: DistrictId | null;
  onSelect: (id: DistrictId) => void;
  /** Districts whose simulation inputs were changed (violet dashed frame). */
  modifiedIds?: ReadonlySet<string>;
  heightClass?: string;
};

type Feat = { properties: { id: DistrictId; nameTr: string } };
const allBounds = L.geoJSON(districts as unknown as GeoJsonObject).getBounds();

/** Keeps the whole province in view, also after container resizes (mobile rotation, tab switches). */
function FitProvince() {
  const map = useMap();
  useEffect(() => {
    const fit = () => {
      map.invalidateSize();
      map.fitBounds(allBounds, { padding: [8, 8] });
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(map.getContainer());
    return () => ro.disconnect();
  }, [map]);
  return null;
}

/**
 * Reusable Karabük district map (Leaflet + OSM). Districts come from the licensed GeoJSON in src/data;
 * colours are the shared EU AQI standard applied to regional MODEL data (grey = no data).
 */
export default function DistrictMap({ byId, selectedId, onSelect, modifiedIds, heightClass = "h-80 sm:h-[28rem]" }: Props) {
  return (
    <MapContainer
      bounds={allBounds}
      boundsOptions={{ padding: [8, 8] }}
      scrollWheelZoom={false}
      className={`nefes-map w-full rounded-xl ${heightClass}`}
    >
      <FitProvince />
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · İlçe sınırları © OpenStreetMap katkıcıları (ODbL), geoBoundaries aracılığıyla'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {(districts.features as unknown as Array<Feat & GeoJsonObject>).map((f) => {
        const id = f.properties.id;
        const r = byId[id];
        const color = regionColor(r);
        const noData = color === NO_DATA_COLOR;
        const selected = selectedId === id;
        const modified = !!modifiedIds?.has(id);
        const eaqi = r?.current?.eaqi;
        const label = `<strong>${f.properties.nameTr}</strong><br>${noData || eaqi == null ? "Veri yok" : `AQI ${Math.round(eaqi)}`}`;
        const sig = `${id}|${color}|${selected}|${modified}|${eaqi ?? "n"}`;
        return (
          <GeoJSON
            key={sig}
            data={f as unknown as GeoJsonObject}
            style={() => ({
              color: modified ? "#a78bfa" : selected ? "#22d3ee" : "#e8f0ff",
              weight: modified ? 4.5 : selected ? 4 : 1.5,
              dashArray: modified ? "9 6" : undefined,
              fillColor: color,
              fillOpacity: noData ? 0.25 : 0.45,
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
