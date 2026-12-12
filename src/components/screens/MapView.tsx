"use client";

import L from "leaflet";
import { Circle, MapContainer, Marker, Polygon, Popup, TileLayer } from "react-leaflet";
import type { Station, WeatherPoint } from "@/lib/contracts";

/** Offset a lat/lon by distance (m) along a bearing (deg, 0 = north). Small-distance approximation. */
function offset(lat: number, lon: number, bearingDeg: number, distM: number): [number, number] {
  const b = (bearingDeg * Math.PI) / 180;
  return [
    lat + (distM * Math.cos(b)) / 111_320,
    lon + (distM * Math.sin(b)) / (111_320 * Math.cos((lat * Math.PI) / 180)),
  ];
}

function centerIcon(color: string, windFrom: number | null) {
  // Wind direction is where the wind comes FROM; the arrow points where it blows TO.
  const rot = windFrom == null ? 0 : (windFrom + 180) % 360;
  return L.divIcon({
    className: "",
    iconSize: [40, 40],
    iconAnchor: [20, 20],
    html: `<div class="nefes-pulse" style="width:40px;height:40px;border-radius:50%;background:#0a1428;border:2px solid ${color};display:flex;align-items:center;justify-content:center;box-shadow:0 0 18px ${color}"><span style="display:block;font-size:22px;line-height:1;color:#e8f0ff;transform:rotate(${rot}deg)">↑</span></div>`,
  });
}

export default function MapView({
  stations,
  wind,
  center,
  color,
  radiusKm,
}: {
  stations: Station[];
  wind: WeatherPoint | null;
  center: { lat: number; lon: number };
  /** Category colour of the current AQI. */
  color: string;
  /** Model grid resolution; circle radius = half a grid cell. */
  radiusKm: number;
}) {
  const R = (radiusKm * 1000) / 2;
  const from = wind?.windDirection ?? null;
  // Downwind wedge: where air from the point is carried (visual aid, not a dispersion model).
  const wedge: Array<[number, number]> | null =
    from == null
      ? null
      : (() => {
          const to = (from + 180) % 360;
          const pts: Array<[number, number]> = [[center.lat, center.lon]];
          for (let a = -28; a <= 28; a += 7) pts.push(offset(center.lat, center.lon, to + a, R * 1.9));
          return pts;
        })();

  return (
    <MapContainer center={[center.lat, center.lon]} zoom={10} scrollWheelZoom={false} className="nefes-map h-80 w-full rounded-xl sm:h-96">
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {wedge && <Polygon positions={wedge} pathOptions={{ color, weight: 1, opacity: 0.5, fillColor: color, fillOpacity: 0.1, dashArray: "2 6" }} />}
      <Circle center={[center.lat, center.lon]} radius={R} pathOptions={{ color, weight: 2, dashArray: "8 6", fillColor: color, fillOpacity: 0.18 }} />
      {stations.map((s) => (
        <Marker key={s.id} position={[s.coordinates.lat, s.coordinates.lon]} icon={centerIcon(color, from)}>
          <Popup>
            <strong>{s.name}</strong>
            <br />
            {s.kind === "model_grid" ? "Bölgesel model noktası — istasyon ölçümü değildir." : "Ölçüm istasyonu"}
            <br />
            Rüzgâr: {from ?? "—"}° yönünden, {wind?.windSpeed ?? "—"} km/sa
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
