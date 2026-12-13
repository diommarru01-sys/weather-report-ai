"""Open-Meteo Forecast API asenkron meteoroloji servisi (Karabük).

Veri kaynağı: Open-Meteo / ulusal hava durumu modelleri. Bu, istasyon
ölçümü DEĞİLDİR ve yanıtta her zaman "model" kökeni olarak işaretlenir.
Eksik değerler None olarak taşınır; sıfırla doldurma yapılmaz.

Hata yönetimi, open_meteo.py servisindeki yaklaşımı (aynı hata sınıfları
ve eşlemeler) yeniden kullanır.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Optional

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.models.weather import (
    CurrentWeatherPoint,
    WeatherCurrentData,
    WeatherUnits,
)
from app.models.common import Coordinates, LocationData, Provenance
from app.services.open_meteo import (
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
    iso_with_offset,
    utc_offset_seconds,
)

# Open-Meteo alan adları -> model alan adları (models/weather.py ile uyumlu)
_FIELD_MAP: Mapping[str, str] = {
    "temperature_2m": "temperature",
    "apparent_temperature": "apparent_temperature",
    "relative_humidity_2m": "humidity",
    "wind_speed_10m": "wind_speed",
    "wind_direction_10m": "wind_direction",
    "precipitation": "precipitation",
}

_DEFAULT_UNITS: Mapping[str, str] = {
    "temperature_2m": "°C",
    "apparent_temperature": "°C",
    "relative_humidity_2m": "%",
    "wind_speed_10m": "km/h",
    "wind_direction_10m": "°",
    "precipitation": "mm",
}


def _to_float(value: Any) -> Optional[float]:
    """Değeri float'a çevirir; sayısal değilse None döndürür.

    Not: Sıcaklık gibi meteoroloji değerleri negatif olabilir; bu yüzden
    hava kalitesindeki "negatif = imkânsız" kuralı burada uygulanmaz.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


class OpenMeteoWeatherService:
    """Karabük için Open-Meteo meteoroloji verisini çeker ve ayrıştırır.

    Test edilebilirlik için dışarıdan bir ``httpx.AsyncClient`` ve isteğe
    bağlı ``base_url`` alır (MockTransport ile sahte yanıt verilebilir).
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        location_name: str = "Karabük",
    ) -> None:
        self._client = client
        self._base_url = base_url or settings.open_meteo_forecast_url
        # İlçe karşılaştırması için konum ve ad override edilebilir.
        self._latitude = settings.karabuk_lat if latitude is None else latitude
        self._longitude = settings.karabuk_lon if longitude is None else longitude
        self._location_name = location_name

    def _build_params(self) -> dict[str, Any]:
        return {
            "latitude": self._latitude,
            "longitude": self._longitude,
            "current": ",".join(_FIELD_MAP),
            "timezone": settings.timezone,
        }

    def for_location(
        self, latitude: float, longitude: float, location_name: str
    ) -> "OpenMeteoWeatherService":
        """Aynı HTTP istemcisiyle başka bir konum için servis örneği üretir.

        İlçe bazlı simülasyon için kullanılır.
        """
        return OpenMeteoWeatherService(
            self._client,
            latitude=latitude,
            longitude=longitude,
            location_name=location_name,
        )

    async def _fetch_raw(self, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """API'ye istek gönderir ve ham sözlüğü döndürür (open_meteo yaklaşımı).

        ``params`` verilmezse güncel-veri parametreleri kullanılır.
        """
        if params is None:
            params = self._build_params()
        try:
            response = await self._client.get(self._base_url, params=params)
        except httpx.TimeoutException as exc:
            raise OpenMeteoTimeoutError(
                "Open-Meteo isteği zaman aşımına uğradı"
            ) from exc
        except httpx.RequestError as exc:
            raise OpenMeteoConnectionError(
                "Open-Meteo servisine ulaşılamadı"
            ) from exc

        if response.status_code != 200:
            reason = self._error_reason(response)
            message = f"Open-Meteo HTTP {response.status_code} döndürdü"
            if reason:
                message += f": {reason}"
            raise OpenMeteoHTTPError(message, status_code=response.status_code)

        try:
            data = response.json()
        except ValueError as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtı JSON olarak ayrıştırılamadı"
            ) from exc
        if not isinstance(data, dict):
            raise OpenMeteoDataError("Open-Meteo yanıtı bir JSON nesnesi değil")
        return data

    @staticmethod
    def _error_reason(response: httpx.Response) -> Optional[str]:
        """Hata yanıtındaki 'reason' alanını güvenle çıkarmayı dener."""
        try:
            body = response.json()
        except ValueError:
            return None
        if isinstance(body, dict):
            reason = body.get("reason")
            if isinstance(reason, str):
                return reason
        return None

    async def get_current(self) -> WeatherCurrentData:
        """Karabük'ün güncel meteoroloji verisini döndürür."""
        raw = await self._fetch_raw()
        try:
            return self._parse(raw)
        except OpenMeteoDataError:
            raise
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtında beklenmeyen alan yapısı"
            ) from exc

    async def get_hourly_forecast(self, hours: int = 48) -> list[CurrentWeatherPoint]:
        """Önümüzdeki N saat için saatlik meteoroloji tahmini (model verisi).

        Dışarı çıkma saati önerilerinin ihtiyaç duyduğu tahmin serisini
        sağlar; mevcut saatten başlar. Eksik değerler None olarak taşınır.
        """
        params: dict[str, Any] = {
            "latitude": self._latitude,
            "longitude": self._longitude,
            "hourly": ",".join(_FIELD_MAP),
            "timezone": settings.timezone,
            "forecast_hours": hours,
        }
        raw = await self._fetch_raw(params)
        try:
            hourly_raw = raw.get("hourly")
            if not isinstance(hourly_raw, dict):
                raise OpenMeteoDataError("Yanıtta 'hourly' bölümü eksik")
            times = hourly_raw.get("time")
            if not isinstance(times, list) or not times:
                raise OpenMeteoDataError("'hourly.time' eksik veya boş")
            offset = utc_offset_seconds(raw)
            columns: dict[str, Any] = {
                name: hourly_raw.get(name) for name in _FIELD_MAP
            }
            points: list[CurrentWeatherPoint] = []
            for index, timestamp in enumerate(times):
                if len(points) >= hours:
                    break
                if not isinstance(timestamp, str):
                    continue
                point_kwargs: dict[str, Optional[float]] = {}
                for om_name, model_name in _FIELD_MAP.items():
                    values = columns[om_name]
                    point_kwargs[model_name] = _to_float(
                        values[index]
                        if isinstance(values, list) and index < len(values)
                        else None
                    )
                point_kwargs["pressure"] = None
                point_kwargs["boundary_layer_height"] = None
                points.append(
                    CurrentWeatherPoint(
                        time=iso_with_offset(timestamp, offset), **point_kwargs
                    )
                )
            return points
        except OpenMeteoDataError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtında beklenmeyen alan yapısı"
            ) from exc

    async def get_hourly_range(
        self, start_date: str, end_date: str
    ) -> list[CurrentWeatherPoint]:
        """Belirtilen tarih aralığı için saatlik meteoroloji serisi.

        AI analiz katmanının 14 günlük penceresi için eklendi. Open-Meteo
        Forecast API'nin ``start_date``/``end_date`` parametreleriyle
        geçmiş model analizi döner; gelecek saatler (varsa) çağıran
        tarafça elenir. Eksik değerler None olarak taşınır.
        """
        params: dict[str, Any] = {
            "latitude": self._latitude,
            "longitude": self._longitude,
            "hourly": ",".join(_FIELD_MAP),
            "timezone": settings.timezone,
            "start_date": start_date,
            "end_date": end_date,
        }
        raw = await self._fetch_raw(params)
        try:
            hourly_raw = raw.get("hourly")
            if not isinstance(hourly_raw, dict):
                raise OpenMeteoDataError("Yanıtta 'hourly' bölümü eksik")
            times = hourly_raw.get("time")
            if not isinstance(times, list) or not times:
                raise OpenMeteoDataError("'hourly.time' eksik veya boş")
            offset = utc_offset_seconds(raw)
            columns: dict[str, Any] = {
                name: hourly_raw.get(name) for name in _FIELD_MAP
            }
            points: list[CurrentWeatherPoint] = []
            for index, timestamp in enumerate(times):
                if not isinstance(timestamp, str):
                    continue
                point_kwargs: dict[str, Optional[float]] = {}
                for om_name, model_name in _FIELD_MAP.items():
                    values = columns[om_name]
                    point_kwargs[model_name] = _to_float(
                        values[index]
                        if isinstance(values, list) and index < len(values)
                        else None
                    )
                point_kwargs["pressure"] = None
                point_kwargs["boundary_layer_height"] = None
                points.append(
                    CurrentWeatherPoint(
                        time=iso_with_offset(timestamp, offset), **point_kwargs
                    )
                )
            return points
        except OpenMeteoDataError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtında beklenmeyen alan yapısı"
            ) from exc

    # ── Ayrıştırma ────────────────────────────────────────────────

    def _parse(self, raw: Mapping[str, Any]) -> WeatherCurrentData:
        current_raw = raw.get("current")
        if not isinstance(current_raw, dict):
            raise OpenMeteoDataError("Yanıtta 'current' bölümü eksik")

        current_time = current_raw.get("time")
        if not isinstance(current_time, str) or not current_time:
            raise OpenMeteoDataError("'current.time' eksik veya geçersiz")

        point_kwargs: dict[str, Optional[float]] = {}
        for om_name, model_name in _FIELD_MAP.items():
            point_kwargs[model_name] = _to_float(current_raw.get(om_name))
        # Bu aşamada istenmeyen sözleşme alanları null'dur.
        point_kwargs["pressure"] = None
        point_kwargs["boundary_layer_height"] = None
        current_point = CurrentWeatherPoint(
            time=iso_with_offset(current_time, utc_offset_seconds(raw)),
            **point_kwargs,
        )

        return WeatherCurrentData(
            location=self._build_location(raw),
            units=self._build_units(raw),
            current=current_point,
            provenance=[self._build_provenance(raw)],
        )

    def _build_location(self, raw: Mapping[str, Any]) -> LocationData:
        return LocationData(
            name=self._location_name,
            coordinates=Coordinates(
                lat=_to_float(raw.get("latitude")) or self._latitude,
                lon=_to_float(raw.get("longitude")) or self._longitude,
                elevation_m=_to_float(raw.get("elevation")),
            ),
        )

    def _build_units(self, raw: Mapping[str, Any]) -> WeatherUnits:
        raw_units = raw.get("current_units") or {}
        if not isinstance(raw_units, Mapping):
            raw_units = {}
        return WeatherUnits(
            temperature=raw_units.get("temperature_2m", _DEFAULT_UNITS["temperature_2m"]),
            apparent_temperature=raw_units.get(
                "apparent_temperature", _DEFAULT_UNITS["apparent_temperature"]
            ),
            humidity=raw_units.get("relative_humidity_2m", _DEFAULT_UNITS["relative_humidity_2m"]),
            wind_speed=raw_units.get("wind_speed_10m", _DEFAULT_UNITS["wind_speed_10m"]),
            wind_direction=raw_units.get("wind_direction_10m", _DEFAULT_UNITS["wind_direction_10m"]),
            precipitation=raw_units.get("precipitation", _DEFAULT_UNITS["precipitation"]),
        )

    def _build_provenance(self, raw: Mapping[str, Any]) -> Provenance:
        # Europe/Istanbul (UTC+3, yaz saati yok)
        offset = timedelta(seconds=utc_offset_seconds(raw))
        fetched_at = datetime.now(timezone(offset)).isoformat(timespec="seconds")
        return Provenance(
            origin="model",
            source="Open-Meteo Forecast API",
            source_url=self._base_url,
            fetched_at=fetched_at,
            note="Meteoroloji model analizi; istasyon ölçümü değildir.",
        )
