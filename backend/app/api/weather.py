"""Meteoroloji API rotaları.

GET /api/weather/current — Karabük'ün güncel meteorolojisi. Yanıt,
frontend sözleşmesindeki ApiResponse zarfına uyar; hata mesajları dahili
ayrıntı ifşa etmez.
"""

from typing import AsyncIterator

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.core.cache import format_age, get_cached_weather_current
from app.core.config import settings
from app.models.air_quality import ApiError
from app.models.weather import WeatherCurrentData, WeatherResponse
from app.services.open_meteo import (
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.weather import OpenMeteoWeatherService

router = APIRouter(prefix="/api/weather", tags=["weather"])


async def get_weather_service() -> AsyncIterator[OpenMeteoWeatherService]:
    """İstek başına bir HTTPX istemcisi ve servis örneği sağlar.

    ``async with`` bloğu, istemcinin istek sonunda düzgün kapatılmasını
    garanti eder.
    """
    async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
        yield OpenMeteoWeatherService(client)


def _error_response(status_code: int, code: str, message_tr: str) -> JSONResponse:
    """Sözleşme zarfıyla uyumlu, dahili ayrıntı içermeyen hata yanıtı."""
    envelope = WeatherResponse(
        ok=False,
        data=None,
        error=ApiError(code=code, message_tr=message_tr),
        used_fallback=False,
    )
    return JSONResponse(
        status_code=status_code, content=envelope.model_dump(by_alias=True)
    )


@router.get("/current", response_model=WeatherResponse)
async def read_current_weather(
    service: OpenMeteoWeatherService = Depends(get_weather_service),
) -> WeatherResponse:
    """Karabük'ün güncel meteoroloji verisi (Open-Meteo model verisi).

    Sıcaklık, nem, rüzgâr hızı/yönü ve yağış. Veri meteoroloji model
    analizi olup istasyon ölçümü değildir; ayrıntılar yanıttaki
    ``provenance`` bölümündedir.
    """
    try:
        result = await get_cached_weather_current(service)
    except OpenMeteoTimeoutError:
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Meteoroloji servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    except OpenMeteoConnectionError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Meteoroloji servisine şu anda ulaşılamıyor.",
        )
    except OpenMeteoHTTPError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Meteoroloji servisi bir hata döndürdü.",
        )
    except OpenMeteoDataError:
        return _error_response(
            502, "INVALID_DATA",
            "Meteoroloji servisinden gelen veri beklenmeyen bir formatta.",
        )
    except OpenMeteoError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Meteoroloji verisi şu anda alınamıyor.",
        )

    data = result.value
    if result.used_fallback:
        provenance = data.provenance[0].model_copy(
            update={
                "note": (data.provenance[0].note or "")
                + f" Veri yaklaşık {format_age(result.age_seconds)} önce alındı; "
                "önbellekteki eski başarılı veri geçici olarak sunuluyor."
            }
        )
        data = data.model_copy(update={"provenance": [provenance]})
    return WeatherResponse(ok=True, data=data, used_fallback=result.used_fallback)
