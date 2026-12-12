"use client";

import L from "leaflet";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import type { Station, WeatherPoint } from "@/lib/contracts";

function windIcon(fromDeg: number | null) {
  // Wind direction is where the wind comes FROM; the arrow points where it blows TO.
  const rot = fromDeg == null ? 0 : (fromDeg + 180) % 360;
  return L.divIcon({
    className: "",
    iconSize: [44, 44],
    iconAnchor: [22, 22],
    html: `<div style="width:44px;height:44px;display:flex;align-items:center;justify-content:center;background:#fff;border:2px solid #0f172a;border-radius:50%;box-shadow:0 1px 4px rgba(0,0,0,.4)"><span style="display:block;font-size:24px;line-height:1;transform:rotate(${rot}deg)">↑</span></div>`,
  });
}

export default function MapView({
  stations,
  wind,
  center,
}: {
  stations: Station[];
  wind: WeatherPoint | null;
  center: { lat: number; lon: number };
}) {
  return (
    <MapContainer
      center={[center.lat, center.lon]}
      zoom={11}
      scrollWheelZoom={false}
      className="h-80 w-full rounded-xl"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {stations.map((s) => (
        <Marker
          key={s.id}
          position={[s.coordinates.lat, s.coordinates.lon]}
          icon={windIcon(wind?.windDirection ?? null)}
        >
          <Popup>
            <strong>{s.name}</strong>
            <br />
            {s.kind === "model_grid"
              ? "Bölgesel model noktası — istasyon ölçümü değildir."
              : "Ölçüm istasyonu"}
            <br />
            Rüzgâr: {wind?.windDirection ?? "—"}° yönünden, {wind?.windSpeed ?? "—"} km/sa
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
