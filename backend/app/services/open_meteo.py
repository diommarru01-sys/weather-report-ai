"""Open-Meteo Air Quality API asenkron istemcisi (Karabük).

Veri kaynağı: Open-Meteo / CAMS Europe bölgesel model analizi (~11 km grid).
Bu, istasyon ölçümü DEĞİLDİR ve yanıtta her zaman "model" kökeni olarak
işaretlenir. Eksik değerler None olarak taşınır; sıfır veya sahte veri
üretilmez.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Mapping, Optional, Tuple

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.models.air_quality import (
    CONTRACT_VERSION,
    AirCurrentData,
    AirHistoryData,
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
    "ozone": "o3",
    "european_aqi": "eaqi",
}

# Kalite hesabında beklenen saatlik alanlar
_SERIES_FIELDS = ("pm2_5", "pm10", "no2", "so2", "co", "o3", "eaqi")
_MISSING_CANDIDATES = ("pm2_5", "pm10", "no2", "so2", "co", "o3")

# Tahmin ufku (saat)
FORECAST_HOURS = 48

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


class OpenMeteoDateRangeError(OpenMeteoError):
    """İstenen tarih aralığı geçersiz ya da API sınırları dışında."""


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


def utc_offset_seconds(raw: Mapping[str, Any]) -> int:
    """Yanıttaki utc_offset_seconds değerini güvenle okur (varsayılan UTC+3)."""
    value = raw.get("utc_offset_seconds")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    return 3 * 3600  # Europe/Istanbul (UTC+3, yaz saati yok)


def istanbul_today() -> date:
    """Europe/Istanbul takvim gününü döndürür.

    Sunucu yerel saatinin gerisinde olduğu bölgelerde (ör. UTC) gece
    yarısı sonrasında "bugün"ün yanlış reddedilmesini önler.
    """
    return datetime.now(timezone(timedelta(hours=3))).date()


def iso_with_offset(timestamp: str, offset_seconds: int) -> str:
    """Yerel ISO zaman damgasına açık UTC offset'i ekler (+03:00 gibi).

    Damgada zaten offset veya Z varsa olduğu gibi döndürülür.
    """
    if "+" in timestamp or timestamp.endswith("Z"):
        return timestamp
    sign = "-" if offset_seconds < 0 else "+"
    hours, remainder = divmod(abs(offset_seconds), 3600)
    return f"{timestamp}{sign}{hours:02d}:{remainder // 60:02d}"


class OpenMeteoAirQualityService:
    """Karabük için Open-Meteo hava kalitesi verisini çeker ve ayrıştırır.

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
        self._base_url = base_url or settings.open_meteo_base_url
        # İlçe karşılaştırması için konum ve ad override edilebilir.
        self._latitude = settings.karabuk_lat if latitude is None else latitude
        self._longitude = settings.karabuk_lon if longitude is None else longitude
        self._location_name = location_name

    def _build_params(self) -> dict[str, Any]:
        fields = ",".join(_FIELD_MAP)
        return {
            "latitude": self._latitude,
            "longitude": self._longitude,
            "current": fields,
            "hourly": fields,
            "timezone": settings.timezone,
            "past_days": 1,
            "forecast_days": 1,
        }

    def for_location(
        self, latitude: float, longitude: float, location_name: str
    ) -> "OpenMeteoAirQualityService":
        """Aynı HTTP istemcisiyle başka bir konum için servis örneği üretir.

        İlçe bazlı simülasyon için; önbellek anahtarları konumdan bağımsız
        olarak çağıran tarafça yönetilir.
        """
        return OpenMeteoAirQualityService(
            self._client,
            latitude=latitude,
            longitude=longitude,
            location_name=location_name,
        )

    async def _fetch_raw(
        self, params: Optional[dict[str, Any]] = None
    ) -> dict[str, Any]:
        """API'ye istek gönderir ve ham sözlüğü döndürür.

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

    # ── Geçmiş veri ───────────────────────────────────────────────

    async def get_history(self, start_date: str, end_date: str) -> AirHistoryData:
        """Belirtilen tarih aralığı için saatlik geçmiş seri döndürür.

        Aralık geçersizse veya Open-Meteo tarafından reddedilirse
        (ör. verinin mevcut olduğu dönemin dışındaysa)
        ``OpenMeteoDateRangeError`` yükselir.
        """
        start = self._parse_iso_date(start_date, "start_date")
        end = self._parse_iso_date(end_date, "end_date")
        if start > end:
            raise OpenMeteoDateRangeError("start_date, end_date'den sonra olamaz")
        if end > istanbul_today():
            raise OpenMeteoDateRangeError("end_date gelecekte olamaz")

        params: dict[str, Any] = {
            "latitude": self._latitude,
            "longitude": self._longitude,
            "hourly": ",".join(_FIELD_MAP),
            "timezone": settings.timezone,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
        }
        try:
            raw = await self._fetch_raw(params)
        except OpenMeteoHTTPError as exc:
            if exc.status_code == 400:
                raise OpenMeteoDateRangeError(
                    f"İstenen tarih aralığı Open-Meteo tarafından desteklenmiyor ({exc})"
                ) from exc
            raise

        try:
            hourly_raw = raw.get("hourly")
            if not isinstance(hourly_raw, dict):
                raise OpenMeteoDataError("Yanıtta 'hourly' bölümü eksik")
            points, invalid_dropped = self._hourly_series(
                hourly_raw, offset_seconds=utc_offset_seconds(raw)
            )
            if not points:
                raise OpenMeteoDataError(
                    "Belirtilen tarih aralığı için veri döndürülmedi"
                )
            requested_hours = (end - start).days * 24 + 24
            return AirHistoryData(
                start_date=start.isoformat(),
                end_date=end.isoformat(),
                location=self._build_location(raw),
                units=self._build_units(raw),
                hourly=points,
                quality=self._build_quality(
                    points, invalid_dropped, window_hours=requested_hours
                ),
                provenance=[self._build_provenance(raw)],
            )
        except OpenMeteoDataError:
            raise
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtında beklenmeyen alan yapısı"
            ) from exc

    async def get_forecast(self) -> AirHistoryData:
        """Mevcut saatten başlayarak sonraki 48 saatlik tahmin serisi.

        Open-Meteo'nun ``forecast_hours`` parametresi kullanılır; geçmiş
        saatler tahmin olarak gösterilmez. Dönüş türü, bu görevdeki
        "yeni model oluşturma" kısıtı nedeniyle mevcut AirHistoryData
        yapısıdır (alanları aynıdır); tahmin aralığı startDate/endDate
        alanlarında taşınır.
        """
        params: dict[str, Any] = {
            "latitude": self._latitude,
            "longitude": self._longitude,
            "hourly": ",".join(_FIELD_MAP),
            "timezone": settings.timezone,
            "forecast_hours": FORECAST_HOURS,
        }
        raw = await self._fetch_raw(params)

        try:
            hourly_raw = raw.get("hourly")
            if not isinstance(hourly_raw, dict):
                raise OpenMeteoDataError("Yanıtta 'hourly' bölümü eksik")
            points, invalid_dropped = self._hourly_series(
                hourly_raw, offset_seconds=utc_offset_seconds(raw)
            )
            points = points[:FORECAST_HOURS]
            if not points:
                raise OpenMeteoDataError("Tahmin verisi döndürülmedi")
            return AirHistoryData(
                start_date=points[0].time[:10],
                end_date=points[-1].time[:10],
                location=self._build_location(raw),
                units=self._build_units(raw),
                hourly=points,
                quality=self._build_quality(
                    points, invalid_dropped, window_hours=FORECAST_HOURS
                ),
                provenance=[
                    self._build_provenance(
                        raw,
                        note="Sonraki 48 saat için bölgesel model tahmini "
                        "(~11 km grid); istasyon ölçümü değildir.",
                    )
                ],
            )
        except OpenMeteoDataError:
            raise
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            raise OpenMeteoDataError(
                "Open-Meteo yanıtında beklenmeyen alan yapısı"
            ) from exc

    @staticmethod
    def _parse_iso_date(value: str, name: str) -> date:
        """YYYY-MM-DD biçimini doğrular; hatalıysa açık hata verir."""
        try:
            return date.fromisoformat(value)
        except (TypeError, ValueError):
            raise OpenMeteoDateRangeError(
                f"{name} geçerli bir YYYY-MM-DD tarihi değil: {value!r}"
            ) from None

    # ── Ayrıştırma ────────────────────────────────────────────────

    def _point_from_row(
        self, time: str, row: Mapping[str, Any], offset_seconds: int = 10800
    ) -> Tuple[AirPoint, int]:
        """Bir Open-Meteo satırını offset'li ISO zaman damgalı AirPoint'e
        çevirir. Dönüşteki int, fiziksel olarak imkânsız bulunup null'a
        çevrilen değer sayısıdır."""
        kwargs: dict[str, Optional[float]] = {}
        dropped = 0
        for om_name, contract_name in _FIELD_MAP.items():
            value, was_invalid = _to_float(row.get(om_name))
            if was_invalid:
                dropped += 1
            kwargs[contract_name] = value
        return AirPoint(
            time=iso_with_offset(time, offset_seconds), **kwargs
        ), dropped

    def _hourly_series(
        self,
        hourly_raw: Mapping[str, Any],
        cutoff_time: Optional[str] = None,
        offset_seconds: int = 10800,
    ) -> Tuple[list[AirPoint], int]:
        """Saatlik seriyi kronolojik AirPoint listesine çevirir.

        ``cutoff_time`` verilirse yalnızca o zamana kadar olan satırlar
        alınır (karşılaştırma offset'siz yerel damgalarla yapılır).
        Dönüş: (noktalar, düşürülen geçersiz değer sayısı).
        """
        times = hourly_raw.get("time")
        if not isinstance(times, list) or not times:
            raise OpenMeteoDataError("'hourly.time' eksik veya boş")
        columns: dict[str, Any] = {
            name: hourly_raw.get(name) for name in _FIELD_MAP
        }
        points: list[AirPoint] = []
        invalid_dropped = 0
        for index, timestamp in enumerate(times):
            if not isinstance(timestamp, str):
                continue
            if cutoff_time is not None and timestamp > cutoff_time:
                break  # ISO yerel saat; sözlük sırası geçerli
            row = {
                name: (
                    values[index]
                    if isinstance(values, list) and index < len(values)
                    else None
                )
                for name, values in columns.items()
            }
            point, dropped = self._point_from_row(
                timestamp, row, offset_seconds
            )
            invalid_dropped += dropped
            points.append(point)
        return points, invalid_dropped

    def _build_location(self, raw: Mapping[str, Any]) -> LocationData:
        return LocationData(
            name=self._location_name,
            coordinates=Coordinates(
                lat=_to_float(raw.get("latitude"))[0] or self._latitude,
                lon=_to_float(raw.get("longitude"))[0] or self._longitude,
                elevation_m=_to_float(raw.get("elevation"))[0],
            ),
        )

    def _parse(self, raw: Mapping[str, Any]) -> AirCurrentData:
        current_raw = raw.get("current")
        hourly_raw = raw.get("hourly")
        if not isinstance(current_raw, dict) or not isinstance(hourly_raw, dict):
            raise OpenMeteoDataError("Yanıtta 'current'/'hourly' bölümü eksik")

        current_time = current_raw.get("time")
        if not isinstance(current_time, str) or not current_time:
            raise OpenMeteoDataError("'current.time' eksik veya geçersiz")

        offset = utc_offset_seconds(raw)
        current_point, dropped_current = self._point_from_row(
            current_time, current_raw, offset
        )
        series, dropped_series = self._hourly_series(
            hourly_raw, cutoff_time=current_time, offset_seconds=offset
        )
        last24 = series[-24:]

        return AirCurrentData(
            contract_version=CONTRACT_VERSION,
            location=self._build_location(raw),
            units=self._build_units(raw),
            current=current_point,
            last_24h=last24,
            quality=self._build_quality(last24, dropped_current + dropped_series),
            provenance=[self._build_provenance(raw)],
        )

    def _build_quality(
        self, points: list[AirPoint], invalid_dropped: int, window_hours: int = 24
    ) -> DataQuality:
        expected = window_hours * len(_SERIES_FIELDS)
        present = sum(
            1
            for point in points
            for field in _SERIES_FIELDS
            if getattr(point, field) is not None
        )
        missing = [
            field
            for field in _MISSING_CANDIDATES
            if any(getattr(point, field) is None for point in points)
        ]
        warnings: list[str] = []
        if len(points) < window_hours:
            warnings.append(
                f"Open-Meteo beklenenden az veri döndürdü "
                f"(n={len(points)}, beklenen={window_hours} saat)."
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
            o3=raw_units.get("ozone", "μg/m³"),
        )

    def _build_provenance(
        self, raw: Mapping[str, Any], note: Optional[str] = None
    ) -> Provenance:
        # Europe/Istanbul (UTC+3, yaz saati yok)
        offset = timedelta(seconds=utc_offset_seconds(raw))
        fetched_at = datetime.now(timezone(offset)).isoformat(timespec="seconds")
        if note is None:
            note = "Bölgesel atmosfer modeli analizi (~11 km grid); istasyon ölçümü değildir."
        return Provenance(
            origin="model",
            source="Open-Meteo Air Quality API (CAMS Europe)",
            source_url=self._base_url,
            fetched_at=fetched_at,
            spatial_resolution_km=11.0,
            note=note,
        )
