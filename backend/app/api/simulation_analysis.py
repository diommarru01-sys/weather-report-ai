"""POST /api/simulation/analyze — GPT senaryo analizi.

Yalnızca analiz butonuyla çağrılmalıdır (slider hareketinde çağrı yok).
Hatalarda sahte GPT yanıtı üretilmez; ApiResponse zarfında hata döner.
İsteğin hedef ilçesi backend'in güvenilir ilçe listesiyle doğrulanır.
"""

import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.rate_limit import analyze_rate_limiter
from app.models.common import ApiError
from app.models.simulation_analysis import (
    SimulationAnalysisRequest,
    SimulationAnalysisResponse,
)
from app.services.districts import DISTRICTS
from app.services.simulation_analysis import (
    AnalysisInvalidOutput,
    AnalysisNotConfigured,
    AnalysisRateLimited,
    AnalysisTimeout,
    AnalysisUpstreamError,
    SimulationAnalysisService,
)

logger = logging.getLogger("nefes.simulation_analysis")
router = APIRouter(tags=["simulation-analysis"])

_service = SimulationAnalysisService()

# İlçe merkezi koordinatları için tolerans (derece); istemci koordinatları
# /api/regions/compare üzerinden backend'den geldiğinden pratikte birebir
# eşleşir; küçük farklar kabul edilir.
_COORDINATE_TOLERANCE = 0.01


def get_analysis_service() -> SimulationAnalysisService:
    return _service


def error_response(status: int, code: str, message_tr: str, headers: dict | None = None) -> JSONResponse:
    env = SimulationAnalysisResponse(
        ok=False, data=None, error=ApiError(code=code, message_tr=message_tr), used_fallback=False
    )
    return JSONResponse(
        status_code=status, content=env.model_dump(by_alias=True), headers=headers
    )


def _validate_district(body: SimulationAnalysisRequest) -> JSONResponse | None:
    """İlçe kimliğini ve koordinatlarını güvenilir listeden doğrular.

    Kimlik Literal tipiyle zaten 422'ye düşer; burada koordinatlar ve
    bilinen kimliğin güvenilir merkez koordinatlarıyla eşleşmesi denetlenir.
    """
    trusted = next(
        (d for d in DISTRICTS if d["id"] == body.district.id), None
    )
    if trusted is None:  # teorik; Literal zaten engeller
        return error_response(
            422, "INVALID_DATA", "Bilinmeyen ilçe kimliği."
        )
    if (
        abs(body.district.coordinates.lat - trusted["lat"]) > _COORDINATE_TOLERANCE
        or abs(body.district.coordinates.lon - trusted["lon"]) > _COORDINATE_TOLERANCE
    ):
        return error_response(
            422, "INVALID_DATA",
            "İlçe koordinatları backend'in güvenilir ilçe listesiyle "
            "uyuşmuyor.",
        )
    return None


@router.post("/api/simulation/analyze", response_model=SimulationAnalysisResponse)
async def analyze_simulation(
    body: SimulationAnalysisRequest,
    request: Request,
    service: SimulationAnalysisService = Depends(get_analysis_service),
):
    district_error = _validate_district(body)
    if district_error is not None:
        return district_error
    client_key = request.client.host if request.client else "unknown"
    wait = analyze_rate_limiter.check(client_key, settings.analyze_rate_limit_per_minute)
    if wait > 0:
        return error_response(
            429, "UPSTREAM_UNAVAILABLE",
            "Çok sık analiz istendi. Lütfen biraz bekleyip tekrar deneyin.",
            headers={"Retry-After": str(int(wait))},
        )
    try:
        data = await service.analyze(body)
    except AnalysisNotConfigured:
        return error_response(
            503, "UPSTREAM_UNAVAILABLE",
            "Yapay zekâ analizi yapılandırılmamış (sunucuda OPENAI_API_KEY tanımlı değil).",
        )
    except AnalysisTimeout:
        return error_response(
            504, "UPSTREAM_UNAVAILABLE",
            "Yapay zekâ servisi zamanında yanıt vermedi. Lütfen tekrar deneyin.",
        )
    except AnalysisRateLimited:
        return error_response(
            429, "UPSTREAM_UNAVAILABLE",
            "Yapay zekâ servisi şu an yoğun (istek sınırı). Lütfen biraz sonra tekrar deneyin.",
            headers={"Retry-After": "30"},
        )
    except AnalysisUpstreamError as exc:
        logger.warning("OpenAI hatası: %s", exc)
        return error_response(
            502, "UPSTREAM_UNAVAILABLE", "Yapay zekâ servisine şu anda ulaşılamıyor."
        )
    except AnalysisInvalidOutput:
        return error_response(
            502, "INVALID_DATA",
            "Yapay zekâ servisi sözleşmeye uygun bir analiz üretemedi.",
        )
    return SimulationAnalysisResponse(ok=True, data=data, used_fallback=False)
