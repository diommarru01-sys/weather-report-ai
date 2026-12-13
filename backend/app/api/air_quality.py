"""Hava kalitesi API rotaları.

Frontend sözleşmesi (src/lib/contracts.ts) GET /api/air/current yolunu
tanımlar; /api/air-quality/current aynı servise bağlı geriye dönük
uyumluluk yoludur. Hata yanıtları sözleşmedeki ApiResponse zarfını
kullanır ve dahili ayrıntı ifşa etmez.
"""

from typing import AsyncIterator, Optional

import httpx
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.api.weather import get_weather_service
from app.core.cache import (
    format_age,
    get_cached_air_current,
    get_cached_air_forecast,
    get_cached_air_history,
    get_cached_weather_current,
    get_cached_weather_forecast,
)
from app.core.config import settings
from app.models.air_quality import (
    AirCurrentData,
    AirHistoryData,
    AirQualityForecastData,
    AirQualityResponse,
    ApiError,
    ForecastPoint,
    Station,
)
from app.models.weather import CurrentWeatherPoint
from app.services.lifestyle import eaqi_category
from app.services.open_meteo import (
    OpenMeteoAirQualityService,
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoDateRangeError,
    OpenMeteoError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.weather import OpenMeteoWeatherService

router = APIRouter(tags=["air-quality"])


async def get_air_quality_service() -> AsyncIterator[OpenMeteoAirQualityService]:
    """İstek başına bir HTTPX istemcisi ve servis örneği sağlar.

    ``async with`` bloğu, istemcinin istek sonunda düzgün kapatılmasını
    garanti eder.
    """
    async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
        yield OpenMeteoAirQualityService(client)


def _error_response(status_code: int, code: str, message_tr: str) -> JSONResponse:
    """Sözleşme zarfıyla uyumlu, dahili ayrıntı içermeyen hata yanıtı."""
    envelope = AirQualityResponse(
        ok=False,
        data=None,
        error=ApiError(code=code, message_tr=message_tr),
        used_fallback=False,
    )
    return JSONResponse(status_code=status_code, content=envelope.model_dump(by_alias=True))


def _plain_summary_tr(points: list[ForecastPoint]) -> str:
    """Sözleşme kuralı: yalnızca veriden gelen sayıları içeren özet."""
    eaqi_values = [point.eaqi for point in points if point.eaqi is not None]
    if not eaqi_values:
        return "Tahmin verisi şu anda yetersiz; EAQI değerleri alınamadı."
    return (
        f"Önümüzdeki {len(points)} saatte Avrupa Hava Kalitesi Endeksi (EAQI) "
        f"en düşük {min(eaqi_values):g}, en yüksek {max(eaqi_values):g} olarak "
        "öngörülüyor. Değerler bölgesel model tahminidir; istasyon ölçümü "
        "değildir."
    )


def _model_grid_stations(data: AirCurrentData) -> list[Station]:
    """Sözleşmedeki stations alanı: yalnızca gerçek model_grid kaydı.

    Gerçek (official) istasyon verisi entegre edilmediği için istasyon
    uydurulmaz; karabük model hücresi tek kayıt olarak listelenir ve
    ``latest`` null'dur (sözleşme kuralı).
    """
    if not data.provenance:
        return []
    return [
        Station(
            id="karabuk-model-grid",
            name=f"{data.location.name} (Open-Meteo model grid noktası)",
            coordinates=data.location.coordinates,
            kind="model_grid",
            pollutants=["pm2_5", "pm10", "no2", "so2", "co", "o3"],
            latest=None,
            provenance=data.provenance[0],
        )
    ]


def _build_forecast_data(
    forecast: AirHistoryData,
    weather_by_time: Optional[dict[str, CurrentWeatherPoint]] = None,
) -> AirQualityForecastData:
    """Servis çıktısını sözleşmedeki AirQualityForecast yapısına çevirir.

    ``category`` mevcut EAQI sınıflandırmasıyla (canonical tablo) doldurulur.
    ``weather``, saatlik meteoroloji tahmini zaman damgasıyla eşleşirse
    doludur; eşleşmeyen saatlerde null'dır.
    """
    weather_by_time = weather_by_time or {}
    points = [
        ForecastPoint(
            **point.model_dump(),
            category=(
                eaqi_category(point.eaqi)[0] if point.eaqi is not None else None
            ),
            weather=weather_by_time.get(point.time),
        )
        for point in forecast.hourly
    ]
    return AirQualityForecastData(
        location=forecast.location,
        units=forecast.units,
        hourly=points,
        plain_summary_tr=_plain_summary_tr(points),
        quality=forecast.quality,
        provenance=forecast.provenance,
    )


@router.get("/api/air/current", response_model=AirQualityResponse)
@router.get("/api/air-quality/current", response_model=AirQualityResponse)
async def read_current_air_quality(
    service: OpenMeteoAirQualityService = Depends(get_air_quality_service),
    weather_service: OpenMeteoWeatherService = Depends(get_weather_service),
) -> AirQualityResponse:
    """Karabük'ün güncel hava kalitesi (Open-Meteo / CAMS model verisi).

    Ekran 1 verisi: güncel değerler + son 24 saat. Veri bölgesel model
    analizi olup istasyon ölçümü değildir; ayrıntılar yanıttaki
    ``provenance`` bölümündedir.
    """
    try:
        air_result = await get_cached_air_current(service)
    except OpenMeteoTimeoutError:
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    except OpenMeteoConnectionError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisine şu anda ulaşılamıyor.",
        )
    except OpenMeteoHTTPError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi bir hata döndürdü.",
        )
    except OpenMeteoDataError:
        return _error_response(
            502, "INVALID_DATA",
            "Hava kalitesi servisinden gelen veri beklenmeyen bir formatta.",
        )
    except OpenMeteoError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi verisi şu anda alınamıyor.",
        )

    data = air_result.value
    used_fallback = air_result.used_fallback
    fallback_warnings: list[str] = []
    if air_result.used_fallback:
        fallback_warnings.append(
            f"Hava kalitesi verisi yaklaşık {format_age(air_result.age_seconds)} "
            "önce alındı; önbellekteki eski başarılı veri geçici olarak sunuluyor."
        )

    # Meteoroloji verisi ekran 1'i zenginleştirir; alınamazsa (ve eski
    # başarılı veri yoksa) boş liste kalır ve hava kalitesi yanıtı yine de
    # döndürülür.
    weather_value = None
    try:
        weather_result = await get_cached_weather_current(weather_service)
        weather_value = weather_result.value
        if weather_result.used_fallback:
            used_fallback = True
            fallback_warnings.append(
                f"Meteoroloji verisi yaklaşık {format_age(weather_result.age_seconds)} "
                "önce alındı; önbellekteki eski başarılı veri geçici olarak sunuluyor."
            )
    except OpenMeteoError:
        weather_value = None

    if fallback_warnings:
        data = data.model_copy(
            update={
                "quality": data.quality.model_copy(
                    update={
                        "warnings": list(data.quality.warnings) + fallback_warnings
                    }
                )
            }
        )
    if weather_value is not None:
        data = data.model_copy(update={"weather": [weather_value.current]})

    # Sözleşme alanları: güncel EAQI kategorisi ve model_grid "istasyonu".
    # currentCategory canonical tablodan; eaqi yoksa null'dır.
    category = (
        eaqi_category(data.current.eaqi)[0]
        if data.current.eaqi is not None
        else None
    )
    data = data.model_copy(
        update={
            "current_category": category,
            "stations": _model_grid_stations(data),
        }
    )

    return AirQualityResponse(ok=True, data=data, used_fallback=used_fallback)


@router.get("/api/air/history", response_model=AirQualityResponse)
async def read_air_history(
    start_date: str = Query(..., description="Başlangıç tarihi (YYYY-MM-DD)"),
    end_date: str = Query(..., description="Bitiş tarihi (YYYY-MM-DD)"),
    service: OpenMeteoAirQualityService = Depends(get_air_quality_service),
) -> AirQualityResponse:
    """Karabük için saatlik geçmiş hava kalitesi serisi (model verisi).

    Kronolojik sıradadır; eksik değerler null'dur. Veri Open-Meteo /
    CAMS model analizidir, istasyon ölçümü değildir.
    """
    try:
        result = await get_cached_air_history(service, start_date, end_date)
    except OpenMeteoDateRangeError as exc:
        return _error_response(
            400, "INVALID_DATA",
            f"Geçersiz veya desteklenmeyen tarih aralığı: {exc}",
        )
    except OpenMeteoTimeoutError:
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    except OpenMeteoConnectionError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisine şu anda ulaşılamıyor.",
        )
    except OpenMeteoHTTPError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi bir hata döndürdü.",
        )
    except OpenMeteoDataError:
        return _error_response(
            502, "INVALID_DATA",
            "Hava kalitesi servisinden gelen veri beklenmeyen bir formatta.",
        )
    except OpenMeteoError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi verisi şu anda alınamıyor.",
        )

    data = result.value
    if result.used_fallback:
        data = data.model_copy(
            update={
                "quality": data.quality.model_copy(
                    update={
                        "warnings": list(data.quality.warnings)
                        + [
                            f"Geçmiş verisi yaklaşık {format_age(result.age_seconds)} "
                            "önce alındı; önbellekteki eski başarılı veri geçici "
                            "olarak sunuluyor."
                        ]
                    }
                )
            }
        )
    return AirQualityResponse(ok=True, data=data, used_fallback=result.used_fallback)


@router.get("/api/air/forecast", response_model=AirQualityResponse)
async def read_air_forecast(
    service: OpenMeteoAirQualityService = Depends(get_air_quality_service),
    weather_service: OpenMeteoWeatherService = Depends(get_weather_service),
) -> AirQualityResponse:
    """Karabük için sonraki 48 saatlik hava kalitesi tahmini (Ekran 5).

    Saatlik seri mevcut saatten başlar; değerler Open-Meteo / CAMS model
    tahminidir, istasyon ölçümü değildir. Saatlik meteoroloji tahmini
    zaman damgasıyla eşleştirilir; alınamazsa hava kalitesi tahmini yine
    döndürülür (weather null + uyarı).
    """
    try:
        result = await get_cached_air_forecast(service)
    except OpenMeteoTimeoutError:
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    except OpenMeteoConnectionError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisine şu anda ulaşılamıyor.",
        )
    except OpenMeteoHTTPError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi bir hata döndürdü.",
        )
    except OpenMeteoDataError:
        return _error_response(
            502, "INVALID_DATA",
            "Hava kalitesi servisinden gelen veri beklenmeyen bir formatta.",
        )
    except OpenMeteoError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi verisi şu anda alınamıyor.",
        )

    # Saatlik meteoroloji tahmini (cache üzerinden). Alınamazsa tahmin
    # bozulmaz: weather null kalır ve quality.warnings'a not eklenir.
    weather_by_time: dict[str, CurrentWeatherPoint] = {}
    weather_warnings: list[str] = []
    used_fallback = result.used_fallback
    try:
        weather_result = await get_cached_weather_forecast(weather_service)
        weather_by_time = {
            point.time: point for point in weather_result.value
        }
        if weather_result.used_fallback:
            used_fallback = True
            weather_warnings.append(
                f"Meteoroloji tahmini yaklaşık {format_age(weather_result.age_seconds)} "
                "önce alındı; önbellekteki eski başarılı veri geçici olarak sunuluyor."
            )
    except OpenMeteoError:
        weather_warnings.append(
            "Saatlik meteoroloji tahmini alınamadı; tahmin noktalarında hava "
            "durumu bilgisi (weather) gösterilmiyor."
        )

    forecast_data = _build_forecast_data(result.value, weather_by_time)
    if result.used_fallback or weather_warnings:
        forecast_data = forecast_data.model_copy(
            update={
                "quality": forecast_data.quality.model_copy(
                    update={
                        "warnings": list(forecast_data.quality.warnings)
                        + (
                            [
                                f"Tahmin verisi yaklaşık {format_age(result.age_seconds)} "
                                "önce alındı; önbellekteki eski başarılı veri geçici "
                                "olarak sunuluyor."
                            ]
                            if result.used_fallback
                            else []
                        )
                        + weather_warnings
                    }
                )
            }
        )
    return AirQualityResponse(
        ok=True, data=forecast_data, used_fallback=used_fallback
    )
