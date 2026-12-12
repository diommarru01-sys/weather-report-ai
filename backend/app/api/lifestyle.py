"""Yaşam tarzı ve simülasyon rotaları.

- GET  /api/lifestyle/current       — otomatik günlük öneriler
- GET  /api/lifestyle/outdoor-hours — en uygun dışarı çıkma saatleri
- POST /api/simulation              — interaktif simülasyon

Hata eşlemesi mevcut yaklaşımı izler: Open-Meteo zaman aşımı → 504,
bağlantı/HTTP hatası → 502, bozuk veri → 502. Hata yanıtları sözleşmedeki
ApiResponse zarfını kullanır.
"""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.api.air_quality import get_air_quality_service
from app.api.weather import get_weather_service
from app.models.common import ApiError
from app.models.lifestyle import LifestyleResponse, SimulationRequest
from app.services.lifestyle import LifestyleService
from app.services.open_meteo import (
    OpenMeteoAirQualityService,
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.weather import OpenMeteoWeatherService

router = APIRouter(tags=["lifestyle"])


async def get_lifestyle_service(
    air_service: OpenMeteoAirQualityService = Depends(get_air_quality_service),
    weather_service: OpenMeteoWeatherService = Depends(get_weather_service),
) -> LifestyleService:
    return LifestyleService(air_service, weather_service)


def _error_response(status_code: int, code: str, message_tr: str) -> JSONResponse:
    envelope = LifestyleResponse(
        ok=False,
        data=None,
        error=ApiError(code=code, message_tr=message_tr),
        used_fallback=False,
    )
    return JSONResponse(
        status_code=status_code, content=envelope.model_dump(by_alias=True)
    )


def _map_errors(exc: Exception) -> JSONResponse:
    if isinstance(exc, OpenMeteoTimeoutError):
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Hava verisi servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    if isinstance(exc, (OpenMeteoConnectionError, OpenMeteoHTTPError)):
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava verisi servisine şu anda ulaşılamıyor.",
        )
    if isinstance(exc, OpenMeteoDataError):
        return _error_response(
            502, "INVALID_DATA",
            "Hava verisi servisinden gelen veri beklenmeyen bir formatta.",
        )
    return _error_response(
        502, "UPSTREAM_UNAVAILABLE",
        "Öneriler için gereken veri şu anda alınamıyor.",
    )


@router.get("/api/lifestyle/current", response_model=LifestyleResponse)
async def read_lifestyle_current(
    service: LifestyleService = Depends(get_lifestyle_service),
) -> LifestyleResponse:
    """Otomatik günlük yaşam önerileri (kıyafet + dış ortam uyarısı).

    Tüm veriler mevcut API'lerden otomatik alınır; kullanıcı değer girmez.
    """
    try:
        data, used_fallback = await service.get_current()
    except OpenMeteoError as exc:
        return _map_errors(exc)
    return LifestyleResponse(ok=True, data=data, used_fallback=used_fallback)


@router.get("/api/lifestyle/outdoor-hours", response_model=LifestyleResponse)
async def read_outdoor_hours(
    activity: Literal["default", "walking", "running", "cycling"] = Query(
        "default", description="Dış ortam aktivitesi türü"
    ),
    service: LifestyleService = Depends(get_lifestyle_service),
) -> LifestyleResponse:
    """Önümüzdeki 48 saat için en uygun dışarı çıkma saatleri.

    Her saat uygun/dikkatli/uygun değil/veri yetersiz olarak değerlendirilir
    ve gerekçeleriyle döner. Hava kalitesi sınıflandırması canonical EAQI
    tablosuna dayanır.
    """
    try:
        data, used_fallback = await service.get_outdoor_hours(activity)
    except OpenMeteoError as exc:
        return _map_errors(exc)
    return LifestyleResponse(ok=True, data=data, used_fallback=used_fallback)


@router.post("/api/simulation", response_model=LifestyleResponse)
async def run_simulation(
    request: SimulationRequest,
    service: LifestyleService = Depends(get_lifestyle_service),
) -> LifestyleResponse:
    """İnteraktif simülasyon: koşulları değiştirip önerileri yeniden hesapla.

    Başlangıç değerleri mevcut API'lerden otomatik alınır. PM2.5/AQI elle
    girilemez; kirlilik senaryosu AI motoru desteklemediği için hesaplanmaz.
    Sonuçlar simülasyon olarak etiketlenir.
    """
    try:
        data, used_fallback = await service.run_simulation(request)
    except OpenMeteoError as exc:
        return _map_errors(exc)
    return LifestyleResponse(ok=True, data=data, used_fallback=used_fallback)
