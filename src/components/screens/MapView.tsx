"use client";

import L from "leaflet";
import { CircleMarker, MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import type { Station, WeatherPoint } from "@/lib/contracts";

export interface MapInfo {
  eaqi: number | null;
  categoryLabel: string;
  time: string;
  source: string;
  kind: string;
}

const compass = (deg: number | null) =>
  deg == null ? "—" : ["K", "KD", "D", "GD", "G", "GB", "B", "KB"][Math.round(deg / 45) % 8];

function centerIcon(color: string, windFrom: number | null) {
  // Wind direction is where the wind comes FROM; the arrow points where it blows TO.
  const rot = windFrom == null ? 0 : (windFrom + 180) % 360;
  return L.divIcon({
    className: "",
    iconSize: [36, 36],
    iconAnchor: [18, 18],
    html: `<div style="width:36px;height:36px;border-radius:50%;background:#0a1428;border:2px solid ${color};display:flex;align-items:center;justify-content:center"><span style="display:block;font-size:20px;line-height:1;color:#e8f0ff;transform:rotate(${rot}deg)">↑</span></div>`,
  });
}

function InfoPopup({ info, wind, name }: { info: MapInfo; wind: WeatherPoint | null; name?: string }) {
  return (
    <div style={{ minWidth: 180, fontSize: 13, lineHeight: 1.45 }}>
      {name && <strong>{name}</strong>}
      <div>
        <strong>EU AQI:</strong> {info.eaqi ?? "—"} ({info.categoryLabel})
      </div>
      <div>
        <strong>Veri türü:</strong> {info.kind}
      </div>
      <div>
        <strong>Kaynak:</strong> {info.source}
      </div>
      <div>
        <strong>Rüzgâr:</strong> {wind?.windSpeed ?? "—"} km/sa, {compass(wind?.windDirection ?? null)} yönünden ({wind?.windDirection ?? "—"}°)
      </div>
      <div>
        <strong>Zaman:</strong> {info.time}
      </div>
      <div style={{ marginTop: 6, color: "#fbbf24" }}>
        Sembolik gösterim: gerçek kirlilik yayılım sınırı veya istasyon kapsama alanı değildir.
      </div>
    </div>
  );
}

export default function MapView({
  stations,
  wind,
  center,
  color,
  info,
}: {
  stations: Station[];
  wind: WeatherPoint | null;
  center: { lat: number; lon: number };
  /** Category colour of the current AQI. */
  color: string;
  info: MapInfo;
}) {
  return (
    <MapContainer center={[center.lat, center.lon]} zoom={11} scrollWheelZoom={false} className="nefes-map h-80 w-full rounded-xl sm:h-96">
      {/* Standard OSM tiles (unfiltered) keep place names readable. */}
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {/* Symbolic marker: fixed screen size (pixels), deliberately NOT a geographic radius. */}
      <CircleMarker center={[center.lat, center.lon]} radius={44} pathOptions={{ color, weight: 2, dashArray: "6 5", fillColor: color, fillOpacity: 0.22 }}>
        <Popup maxWidth={240} autoPanPaddingTopLeft={[16, 90]} autoPanPaddingBottomRight={[16, 16]}>
          <InfoPopup info={info} wind={wind} />
        </Popup>
      </CircleMarker>
      {stations.map((s) => (
        <Marker key={s.id} position={[s.coordinates.lat, s.coordinates.lon]} icon={centerIcon(color, wind?.windDirection ?? null)}>
          <Popup maxWidth={240} autoPanPaddingTopLeft={[16, 90]} autoPanPaddingBottomRight={[16, 16]}>
            <InfoPopup
              info={info}
              wind={wind}
              name={s.kind === "model_grid" ? `${s.name}` : s.name}
            />
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
