"""POST /api/simulation/scenario — deterministik senaryo değerlendirmesi.

GPT/OpenAI çağrısı yapmaz: harita göstergesinin güncellenebilmesi için
yapay zekâ servisi zorunlu değildir. Manuel kirletici değerlerinden
senaryo EAQI'sini (geçerli hesap mümkünse) ve deneysel senaryo
göstergesini hesaplar. Canlı veriler ve diğer ilçeler değiştirilmez.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.models.common import ApiError
from app.models.scenario_assessment import (
    ScenarioAssessmentRequest,
    ScenarioAssessmentResponse,
)
from app.services.scenario_assessment import assess_scenario

router = APIRouter(tags=["scenario-assessment"])


def _error_response(status: int, code: str, message_tr: str) -> JSONResponse:
    envelope = ScenarioAssessmentResponse(
        ok=False, data=None, error=ApiError(code=code, message_tr=message_tr),
        used_fallback=False,
    )
    return JSONResponse(
        status_code=status, content=envelope.model_dump(by_alias=True)
    )


@router.post(
    "/api/simulation/scenario", response_model=ScenarioAssessmentResponse
)
def assess_scenario_endpoint(body: ScenarioAssessmentRequest) -> ScenarioAssessmentResponse:
    """Senaryo değerlendirmesi (GPT'den bağımsız, deterministik).

    - Kirletici değiştirilmediyse canlı model EAQI'si geçerli EAQI olarak
      döner; tek saatlik manuel değerlerle EAQI hesaplanmaz (null +
      açıklama).
    - scenarioIndicator DENEYSEL bir göstergedir; EAQI değildir.
    """
    try:
        data = assess_scenario(body.input, body.baseline)
    except Exception:
        return _error_response(
            500, "INTERNAL", "Senaryo değerlendirmesi hesaplanamadı."
        )
    return ScenarioAssessmentResponse(ok=True, data=data, used_fallback=False)
