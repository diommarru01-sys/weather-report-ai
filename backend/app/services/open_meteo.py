"""Open-Meteo Air Quality API asenkron istemcisi (Karabük).

Veri kaynağı: Open-Meteo / CAMS Europe bölgesel model analizi (~11 km grid).
Bu, istasyon ölçümü DEĞİLDİR ve yanıtta her zaman "model" kökeni olarak
işaretlenir. Eksik değerler None olarak taşınır; sıfır veya sahte veri
üretilmez.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Optional, Tuple

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.models.air_quality import (
    CONTRACT_VERSION,
    AirCurrentData,
    AirPoint,
    Coordinates,
    DataQuality,
    LocationData,
    Provenance,
    Units,
)

# Open-Meteo alan adları -> sözleşme (contracts.ts) alan adları
_FIELD_MAP: Mapping[str, str] = {
    "pm2_5": "pm2_5",
    "pm10": "pm10",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "carbon_monoxide": "co",
    "european_aqi": "eaqi",
}

# Kalite hesabında beklenen saatlik alanlar (o3 bu aşamada istenmez)
_SERIES_FIELDS = ("pm2_5", "pm10", "no2", "so2", "co", "eaqi")
_MISSING_CANDIDATES = ("pm2_5", "pm10", "no2", "so2", "co")

_DEFAULT_UNITS: Mapping[str, str] = {
    "pm2_5": "μg/m³",
    "pm10": "μg/m³",
    "no2": "μg/m³",
    "so2": "μg/m³",
    "co": "μg/m³",
}


class OpenMeteoError(Exception):
    """Open-Meteo servisinden veri alınamadı (temel hata türü)."""


class OpenMeteoTimeoutError(OpenMeteoError):
    """İstek zaman aşımına uğradı."""


class OpenMeteoConnectionError(OpenMeteoError):
    """Servise ağ üzerinden ulaşılamadı."""


class OpenMeteoHTTPError(OpenMeteoError):
    """Servis beklenmeyen bir HTTP durum kodu döndürdü."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


class OpenMeteoDataError(OpenMeteoError):
    """Yanıt bozuk ya da beklenmeyen alan yapısında."""


def _to_float(value: Any) -> Tuple[Optional[float], bool]:
    """Değeri float'a çevirir. Dönüş: (değer, geçersiz_mi).

    Sayısal olmayan (None dahil) -> (None, False): eksik veri.
    Negatif -> (None, True): fiziksel olarak imkânsız, düşürüldü.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, False
    if value < 0:
        return None, True
    return float(value), False


class OpenMeteoAirQualityService:
    """Karabük için Open-Meteo hava kalitesi verisini çeker ve ayrıştırır.

    Test edilebilirlik için dışarıdan bir ``httpx.AsyncClient`` ve isteğe
    bağlı ``base_url`` alır (MockTransport ile sahte yanıt verilebilir).
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: Optional[str] = None,
    ) -> None:
        self._client = client
        self._base_url = base_url or settings.open_meteo_base_url

    def _build_params(self) -> dict[str, Any]:
        fields = ",".join(_FIELD_MAP)
        return {
            "latitude": settings.karabuk_lat,
            "longitude": settings.karabuk_lon,
            "current": fields,
            "hourly": fields,
            "timezone": settings.timezone,
            "past_days": 1,
            "forecast_days": 1,
        }

    async def _fetch_raw(self) -> dict[str, Any]:
        """API'ye istek gönderir ve ham sözlüğü döndürür."""
        try:
            response = await self._client.get(
                self._base_url, params=self._build_params()
            )
        except httpx.TimeoutException as exc:
            raise OpenMeteoTimeoutError(
                "Open-Meteo isteği zaman aşımına uğradı"
            ) from exc
        except httpx.RequestError as exc:
            raise OpenMeteoConnectionError(
                "Open-Meteo servisine ulaşılamadı"
            ) from exc

        if response.status_code != 200:
            raise OpenMeteoHTTPError(
                f"Open-Meteo HTTP {response.status_code} döndürdü",
                status_code=response.status_code,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtı JSON olarak ayrıştırılamadı"
            ) from exc
        if not isinstance(data, dict):
            raise OpenMeteoDataError("Open-Meteo yanıtı bir JSON nesnesi değil")
        return data

    async def get_current(self) -> AirCurrentData:
        """Güncel hava kalitesi + son 24 saat verisini döndürür."""
        raw = await self._fetch_raw()
        try:
            return self._parse(raw)
        except OpenMeteoDataError:
            raise
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtında beklenmeyen alan yapısı"
            ) from exc

    # ── Ayrıştırma ────────────────────────────────────────────────

    def _point_from_row(
        self, time: str, row: Mapping[str, Any]
    ) -> Tuple[AirPoint, int]:
        """Bir Open-Meteo satırını AirPoint'e çevirir. Dönüşteki int,
        fiziksel olarak imkânsız bulunup null'a çevrilen değer sayısıdır."""
        kwargs: dict[str, Optional[float]] = {}
        dropped = 0
        for om_name, contract_name in _FIELD_MAP.items():
            value, was_invalid = _to_float(row.get(om_name))
            if was_invalid:
                dropped += 1
            kwargs[contract_name] = value
        kwargs["o3"] = None  # bu aşamada istenmiyor
        return AirPoint(time=time, **kwargs), dropped

    def _parse(self, raw: Mapping[str, Any]) -> AirCurrentData:
        current_raw = raw.get("current")
        hourly_raw = raw.get("hourly")
        if not isinstance(current_raw, dict) or not isinstance(hourly_raw, dict):
            raise OpenMeteoDataError("Yanıtta 'current'/'hourly' bölümü eksik")

        current_time = current_raw.get("time")
        if not isinstance(current_time, str) or not current_time:
            raise OpenMeteoDataError("'current.time' eksik veya geçersiz")

        times = hourly_raw.get("time")
        if not isinstance(times, list) or not times:
            raise OpenMeteoDataError("'hourly.time' eksik veya boş")

        invalid_dropped = 0

        current_point, dropped = self._point_from_row(current_time, current_raw)
        invalid_dropped += dropped

        # Saatlik seriler: yalnızca güncel saate kadar olanlar, son 24'ü.
        series: list[AirPoint] = []
        columns: dict[str, Any] = {
            name: hourly_raw.get(name) for name in _FIELD_MAP
        }
        for index, timestamp in enumerate(times):
            if not isinstance(timestamp, str):
                continue
            if timestamp > current_time:  # ISO yerel saat; sözlük sırası geçerli
                break
            row = {
                name: (
                    values[index]
                    if isinstance(values, list) and index < len(values)
                    else None
                )
                for name, values in columns.items()
            }
            point, dropped = self._point_from_row(timestamp, row)
            invalid_dropped += dropped
            series.append(point)
        last24 = series[-24:]

        quality = self._build_quality(last24, invalid_dropped)
        units = self._build_units(raw)
        provenance = self._build_provenance(raw)

        return AirCurrentData(
            contract_version=CONTRACT_VERSION,
            location=LocationData(
                name="Karabük",
                coordinates=Coordinates(
                    lat=_to_float(raw.get("latitude"))[0] or settings.karabuk_lat,
                    lon=_to_float(raw.get("longitude"))[0] or settings.karabuk_lon,
                    elevation_m=_to_float(raw.get("elevation"))[0],
                ),
            ),
            units=units,
            current=current_point,
            last_24h=last24,
            quality=quality,
            provenance=[provenance],
        )

    def _build_quality(
        self, last24: list[AirPoint], invalid_dropped: int
    ) -> DataQuality:
        expected = 24 * len(_SERIES_FIELDS)
        present = sum(
            1
            for point in last24
            for field in _SERIES_FIELDS
            if getattr(point, field) is not None
        )
        missing = [
            field
            for field in _MISSING_CANDIDATES
            if any(getattr(point, field) is None for point in last24)
        ]
        warnings: list[str] = [
            "Ozon (O3) bu aşamada Open-Meteo'dan istenmedi; o3 alanı null."
        ]
        if len(last24) < 24:
            warnings.append(
                f"Open-Meteo 24 saatten az veri döndürdü (n={len(last24)})."
            )
        completeness = round(present / expected, 4) if expected else 0.0
        return DataQuality(
            completeness=completeness,
            expected_points=expected,
            present_points=present,
            missing=missing,
            invalid_values_dropped=invalid_dropped,
            warnings=warnings,
        )

    def _build_units(self, raw: Mapping[str, Any]) -> Units:
        raw_units = raw.get("hourly_units") or raw.get("current_units") or {}
        if not isinstance(raw_units, Mapping):
            raw_units = {}
        return Units(
            pm2_5=raw_units.get("pm2_5", _DEFAULT_UNITS["pm2_5"]),
            pm10=raw_units.get("pm10", _DEFAULT_UNITS["pm10"]),
            no2=raw_units.get("nitrogen_dioxide", _DEFAULT_UNITS["no2"]),
            so2=raw_units.get("sulphur_dioxide", _DEFAULT_UNITS["so2"]),
            co=raw_units.get("carbon_monoxide", _DEFAULT_UNITS["co"]),
        )

    def _build_provenance(self, raw: Mapping[str, Any]) -> Provenance:
        utc_offset = raw.get("utc_offset_seconds")
        offset = (
            timedelta(seconds=utc_offset)
            if isinstance(utc_offset, (int, float)) and not isinstance(utc_offset, bool)
            else timedelta(hours=3)  # Europe/Istanbul (UTC+3, yaz saati yok)
        )
        fetched_at = datetime.now(timezone(offset)).isoformat(timespec="seconds")
        return Provenance(
            origin="model",
            source="Open-Meteo Air Quality API (CAMS Europe)",
            source_url=self._base_url,
            fetched_at=fetched_at,
            spatial_resolution_km=11.0,
            note="Bölgesel atmosfer modeli analizi (~11 km grid); istasyon ölçümü değildir.",
        )
