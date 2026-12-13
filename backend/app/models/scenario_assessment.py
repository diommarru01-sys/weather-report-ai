"""Deterministik senaryo değerlendirmesi modelleri (GPT'den bağımsız).

POST /api/simulation/scenario yanıtı ve POST /api/simulation/analyze
yanıtındaki senaryo AQI alanları bu modellerden gelir.

Kurallar:
- `scenarioEaqi` yalnızca geçerli bir EAQI hesaplanabildiğinde doludur
  (kullanıcı kirletici değiştirmediyse canlı model EAQI'si). Tek saatlik
  senaryo değerleri standart ortalama sürelerinin yerine kullanılamaz →
  null + açıklayıcı yöntem metni.
- `scenarioIndicator` DENEYSEL bir göstergedir; gerçek EAQI değildir,
  EAQI kategorileriyle karıştırılmamalıdır (`isEaqi: false`).
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.common import ApiError, CONTRACT_VERSION
from app.models.simulation_analysis import (
    Baseline,
    ScenarioIndicator,
    SimulationInput,
)


class _Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ScenarioAssessmentData(_Camel):
    """Deterministik senaryo değerlendirmesi (GPT'den bağımsız)."""

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    input_echo: SimulationInput
    """Yalnızca geçerli hesap varsa dolu; aksi halde null + açıklama."""
    scenario_eaqi: Optional[float] = Field(default=None, serialization_alias="scenarioEaqi")
    scenario_eaqi_category_id: Optional[str] = Field(
        default=None, serialization_alias="scenarioEaqiCategoryId"
    )
    scenario_eaqi_method_tr: str = Field(serialization_alias="scenarioEaqiMethodTr")
    scenario_indicator: ScenarioIndicator = Field(
        serialization_alias="scenarioIndicator"
    )
    provenance: List = Field(default_factory=list)


class ScenarioAssessmentRequest(_Camel):
    """POST /api/simulation/scenario isteği.

    input/baseline, /api/simulation/analyze isteğindeki aynı nesnelerdir;
    district ve localResult gerekmez (hesap bunları kullanmaz).
    """

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    contract_version: str = CONTRACT_VERSION
    language: Literal["tr"] = "tr"
    input: SimulationInput
    baseline: Baseline


class ScenarioAssessmentResponse(_Camel):
    """Sözleşmedeki ApiResponse zarfı (senaryo değerlendirmesi için)."""

    ok: bool
    data: Optional[ScenarioAssessmentData] = None
    error: Optional[ApiError] = None
    used_fallback: bool = False
