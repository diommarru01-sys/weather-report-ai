"""AI analiz ve raporlama rotaları.

- GET /api/analysis/sources   — Ekran 2: kaynak hipotezleri
- GET /api/analysis/priorities — Ekran 3: öncelikli müdahaleler
- GET /api/report             — Ekran 6: belediye karar destek raporu

Hata eşlemesi: Open-Meteo zaman aşımı → 504, bağlantı/HTTP hatası → 502,
bozuk dış veri → 502, AI motoru hatası → 500. Hata yanıtları sözleşmedeki
ApiResponse zarfını kullanır ve dahili ayrıntı ifşa etmez.
"""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.air_quality import get_air_quality_service
from app.api.weather import get_weather_service
from app.models.analysis import AnalysisResponse
from app.models.common import ApiError
from app.services.analysis import AirAnalysisService, AnalysisEngineError
from app.services.open_meteo import (
    OpenMeteoAirQualityService,
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.weather import OpenMeteoWeatherService

router = APIRouter(tags=["analysis"])


async def get_analysis_service(
    air_service: OpenMeteoAirQualityService = Depends(get_air_quality_service),
    weather_service: OpenMeteoWeatherService = Depends(get_weather_service),
) -> AirAnalysisService:
    """İstek başına bir analiz servisi sağlar (alt servisler paylaşımlı)."""
    return AirAnalysisService(air_service, weather_service)


def _error_response(status_code: int, code: str, message_tr: str) -> JSONResponse:
    """Sözleşme zarfıyla uyumlu, dahili ayrıntı içermeyen hata yanıtı."""
    envelope = AnalysisResponse(
        ok=False,
        data=None,
        error=ApiError(code=code, message_tr=message_tr),
        used_fallback=False,
    )
    return JSONResponse(
        status_code=status_code, content=envelope.model_dump(by_alias=True)
    )


def _map_analysis_errors(exc: Exception) -> JSONResponse:
    """Analiz katmanındaki istisnaları sözleşme zarfıyla eşler."""
    if isinstance(exc, OpenMeteoTimeoutError):
        return _error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    if isinstance(exc, (OpenMeteoConnectionError, OpenMeteoHTTPError)):
        return _error_response(
            502, "UPSTREAM_UNAVAILABLE",
            "Hava kalitesi servisine şu anda ulaşılamıyor.",
        )
    if isinstance(exc, OpenMeteoDataError):
        return _error_response(
            502, "INVALID_DATA",
            "Hava kalitesi servisinden gelen veri beklenmeyen bir formatta.",
        )
    if isinstance(exc, AnalysisEngineError):
        return _error_response(
            500, "INTERNAL",
            "AI analiz motoru şu anda çalıştırılamıyor. Lütfen tekrar deneyin.",
        )
    return _error_response(
        502, "UPSTREAM_UNAVAILABLE",
        "Analiz için gereken veri şu anda alınamıyor.",
    )


@router.get("/api/analysis/sources", response_model=AnalysisResponse)
async def read_source_analysis(
    service: AirAnalysisService = Depends(get_analysis_service),
) -> AnalysisResponse:
    """Kirlilik kaynak hipotezleri (Ekran 2).

    Trafik, ısınma, sanayi, atık ve belirsiz kaynakların kanıt temelli
    olasılık analizi. Puanlar deneysel hipotez skorlarıdır; emisyon katkı
    payı değildir.
    """
    try:
        data, used_fallback = await service.get_source_analysis()
    except (OpenMeteoError, AnalysisEngineError) as exc:
        return _map_analysis_errors(exc)  # type: ignore[arg-type]
    return AnalysisResponse(ok=True, data=data, used_fallback=used_fallback)


@router.get("/api/analysis/priorities", response_model=AnalysisResponse)
async def read_priorities(
    service: AirAnalysisService = Depends(get_analysis_service),
) -> AnalysisResponse:
    """Öncelikli müdahaleler (Ekran 3).

    Öneriler mevcut hava kalitesi ve kaynak analizine göre etki ve
    uygulanabilirliğe göre sıralanır. Faydalar potansiyeldir; kesin
    yüzdesel iyileşme vaat edilmez.
    """
    try:
        data, used_fallback = await service.get_priorities()
    except (OpenMeteoError, AnalysisEngineError) as exc:
        return _map_analysis_errors(exc)  # type: ignore[arg-type]
    return AnalysisResponse(ok=True, data=data, used_fallback=used_fallback)


@router.get("/api/report", response_model=AnalysisResponse)
async def read_municipality_report(
    service: AirAnalysisService = Depends(get_analysis_service),
) -> AnalysisResponse:
    """Belediye için Türkçe karar destek raporu (Ekran 6).

    Rapor, mevcut AI motorunun rapor üretim fonksiyonuyla hazırlanır.
    Gemini API anahtarı tanımlı değilse motorun yerel şablon alternatifi
    kullanılır. Verinin Open-Meteo model verisi olduğu raporda belirtilir.
    """
    try:
        data, used_fallback = await service.get_report()
    except (OpenMeteoError, AnalysisEngineError) as exc:
        return _map_analysis_errors(exc)  # type: ignore[arg-type]
    return AnalysisResponse(ok=True, data=data, used_fallback=used_fallback)
