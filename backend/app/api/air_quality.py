"""Hava kalitesi API rotaları.

Frontend sözleşmesi (src/lib/contracts.ts) GET /api/air/current yolunu
tanımlar; /api/air-quality/current aynı servise bağlı geriye dönük
uyumluluk yoludur. Hata yanıtları sözleşmedeki ApiResponse zarfını
kullanır ve dahili ayrıntı ifşa etmez.
"""

from typing import AsyncIterator

import httpx
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.api.weather import get_weather_service
from app.core.config import settings
from app.models.air_quality import (
    AirHistoryData,
    AirQualityForecastData,
    AirQualityResponse,
    ApiError,
    ForecastPoint,
)
from app.models.weather import CurrentWeatherPoint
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


def _build_forecast_data(forecast: AirHistoryData) -> AirQualityForecastData:
    """Servis çıktısını sözleşmedeki AirQualityForecast yapısına çevirir.

    ``category`` ve saatlik ``weather`` henüz üretilmediğinden null'dur.
    """
    points = [ForecastPoint(**point.model_dump()) for point in forecast.hourly]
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
        data = await service.get_current()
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

    # Meteoroloji verisi ekran 1'i zenginleştirir; alınamazsa boş liste
    # kalır ve hava kalitesi yanıtı yine de döndürülür.
    weather_points: list[CurrentWeatherPoint] = []
    try:
        weather = await weather_service.get_current()
        weather_points = [weather.current]
    except OpenMeteoError:
        weather_points = []
    data = data.model_copy(update={"weather": weather_points})

    return AirQualityResponse(ok=True, data=data, used_fallback=False)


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
        data = await service.get_history(start_date, end_date)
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

    return AirQualityResponse(ok=True, data=data, used_fallback=False)


@router.get("/api/air/forecast", response_model=AirQualityResponse)
async def read_air_forecast(
    service: OpenMeteoAirQualityService = Depends(get_air_quality_service),
) -> AirQualityResponse:
    """Karabük için sonraki 48 saatlik hava kalitesi tahmini (Ekran 5).

    Saatlik seri mevcut saatten başlar; değerler Open-Meteo / CAMS model
    tahminidir, istasyon ölçümü değildir.
    """
    try:
        forecast = await service.get_forecast()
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

    return AirQualityResponse(
        ok=True, data=_build_forecast_data(forecast), used_fallback=False
    )
