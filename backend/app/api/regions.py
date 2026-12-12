"""Bölge karşılaştırma rotası.

GET /api/regions/compare — Karabük'ün altı ilçesinde hava kalitesi ve
meteoroloji karşılaştırması. Veriler Open-Meteo model verisidir; resmî
istasyon ölçümü olarak sunulmaz.
"""

from typing import AsyncIterator

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.models.common import ApiError
from app.models.lifestyle import RegionsResponse
from app.services.open_meteo import (
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.regions import RegionComparisonService

router = APIRouter(tags=["regions"])


async def get_region_service() -> AsyncIterator[RegionComparisonService]:
    """İstek başına tek HTTPX istemcisi ve karşılaştırma servisi sağlar."""
    async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
        yield RegionComparisonService(client)


def _error_response(status_code: int, code: str, message_tr: str) -> JSONResponse:
    envelope = RegionsResponse(
        ok=False,
        data=None,
        error=ApiError(code=code, message_tr=message_tr),
        used_fallback=False,
    )
    return JSONResponse(
        status_code=status_code, content=envelope.model_dump(by_alias=True)
    )


@router.get("/api/regions/compare", response_model=RegionsResponse)
async def read_region_comparison(
    service: RegionComparisonService = Depends(get_region_service),
) -> RegionsResponse:
    """Karabük ilçeleri karşılaştırması (model verisi, ~11 km grid)."""
    try:
        data, used_fallback = await service.compare()
    except OpenMeteoTimeoutError:
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Hava verisi servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    except (OpenMeteoConnectionError, OpenMeteoHTTPError):
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava verisi servisine şu anda ulaşılamıyor.",
        )
    except OpenMeteoDataError:
        return _error_response(
            502, "INVALID_DATA",
            "Hava verisi servisinden gelen veri beklenmeyen bir formatta.",
        )
    except OpenMeteoError:
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Bölge verisi şu anda alınamıyor.",
        )
    return RegionsResponse(ok=True, data=data, used_fallback=used_fallback)
