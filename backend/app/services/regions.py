"""Karabük ilçeleri hava kalitesi ve meteoroloji karşılaştırma servisi.

İlçe koordinatları Open-Meteo Geocoding API ile doğrulanmıştır. Veriler
Open-Meteo / CAMS bölgesel model analizidir (~11 km grid); resmî istasyon
ölçümü değildir. Aynı model hücresine düşen ilçeler yanıtta açıkça
belirtilir; hiçbir değer uydurulmaz — alınamayan ilçe verisi
``dataAvailable: false`` olarak işaretlenir.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Tuple

import httpx

from app.core.cache import cache
from app.core.config import settings
from app.models.common import Coordinates
from app.models.lifestyle import RegionComparisonData, RegionData, RegionWeatherSummary
from app.services.lifestyle import eaqi_category
from app.services.open_meteo import OpenMeteoAirQualityService, OpenMeteoError
from app.services.weather import OpenMeteoWeatherService

# Karabük ilçeleri — koordinatlar Open-Meteo Geocoding API ile doğrulandı.
DISTRICTS: list[dict[str, Any]] = [
    {"id": "karabuk-merkez", "name": "Karabük Merkez", "lat": 41.20488, "lon": 32.62768},
    {"id": "safranbolu", "name": "Safranbolu", "lat": 41.25083, "lon": 32.69417},
    {"id": "yenice", "name": "Yenice", "lat": 41.19962, "lon": 32.33133},
    {"id": "eskipazar", "name": "Eskipazar", "lat": 40.94298, "lon": 32.53091},
    {"id": "eflani", "name": "Eflani", "lat": 41.42289, "lon": 32.95761},
    {"id": "ovacik", "name": "Ovacık", "lat": 41.07661, "lon": 32.91994},
]

_REGION_NOTE = (
    "Veriler Open-Meteo / CAMS bölgesel model analizidir (~11 km grid); resmî "
    "istasyon ölçümü değildir. Aynı model hücresine düşen ilçelerde değerler "
    "aynı olabilir ve bu durum ilçe başında belirtilir."
)


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=3))).isoformat(timespec="seconds")


class RegionComparisonService:
    """Tek bir HTTPX istemcisiyle altı ilçeyi karşılaştırır."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def compare(self) -> Tuple[RegionComparisonData, bool]:
        regions: list[RegionData] = []
        used_any_fallback = False
        # Model hücresi gruplaması: yuvarlanmış grid koordinatına göre.
        grid_groups: dict[tuple[float, float], list[str]] = {}
        unavailable: list[str] = []

        for district in DISTRICTS:
            air_service = OpenMeteoAirQualityService(
                self._client,
                latitude=district["lat"],
                longitude=district["lon"],
                location_name=district["name"],
            )
            weather_service = OpenMeteoWeatherService(
                self._client,
                latitude=district["lat"],
                longitude=district["lon"],
                location_name=district["name"],
            )

            air = None
            weather = None
            provenance: list = []
            try:
                air_result = await cache.get_or_fetch(
                    f"air:current:region:{district['id']}",
                    ttl_seconds=settings.cache_ttl_air_current,
                    stale_seconds=settings.cache_fallback_current,
                    fetch=air_service.get_current,
                )
                air = air_result.value
                provenance.extend(air.provenance)
                if air_result.used_fallback:
                    used_any_fallback = True
            except OpenMeteoError:
                air = None
            try:
                weather_result = await cache.get_or_fetch(
                    f"weather:current:region:{district['id']}",
                    ttl_seconds=settings.cache_ttl_weather_current,
                    stale_seconds=settings.cache_fallback_current,
                    fetch=weather_service.get_current,
                )
                weather = weather_result.value
                provenance.extend(weather.provenance)
                if weather_result.used_fallback:
                    used_any_fallback = True
            except OpenMeteoError:
                weather = None

            if air is None:
                unavailable.append(district["name"])

            category = (
                eaqi_category(air.current.eaqi)
                if air is not None and air.current.eaqi is not None
                else None
            )
            grid_key = (
                round(air.location.coordinates.lat, 1),
                round(air.location.coordinates.lon, 1),
            ) if air is not None else None
            if grid_key is not None:
                grid_groups.setdefault(grid_key, []).append(district["name"])

            regions.append(
                RegionData(
                    id=district["id"],
                    name_tr=district["name"],
                    coordinates=Coordinates(lat=district["lat"], lon=district["lon"]),
                    data_available=air is not None or weather is not None,
                    current=air.current if air is not None else None,
                    eaqi_category_id=category[0] if category else None,
                    eaqi_category_label_tr=category[1] if category else None,
                    weather=(
                        RegionWeatherSummary(
                            temperature=weather.current.temperature,
                            apparent_temperature=weather.current.apparent_temperature,
                            wind_speed=weather.current.wind_speed,
                            wind_direction=weather.current.wind_direction,
                            precipitation=weather.current.precipitation,
                        )
                        if weather is not None
                        else None
                    ),
                    provenance=provenance,
                )
            )

        # Aynı model hücresini paylaşan ilçeleri işaretle.
        for region in regions:
            shared: list[str] = []
            for names in grid_groups.values():
                if len(names) > 1 and region.name_tr in names:
                    shared = [n for n in names if n != region.name_tr]
                    break
            region.same_grid_with = shared

        note = _REGION_NOTE
        if unavailable:
            note += (
                " Şu ilçelerin verisi alınamadı: " + ", ".join(unavailable) + "."
            )

        return (
            RegionComparisonData(
                generated_at=_now_iso(),
                regions=regions,
                note_tr=note,
                provenance=[],
            ),
            used_any_fallback,
        )
