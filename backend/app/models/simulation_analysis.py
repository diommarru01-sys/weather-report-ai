"""POST /api/simulation/analyze sözleşmesi (feature/frontend @febfda3 ile uyumlu).

Alan adları src/lib/contracts.ts'deki SimulationInput /
SimulationAnalysisRequest / SimulationAnalysisResponse tiplerinden birebir
alınmıştır (camelCase JSON).
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.common import ApiError, Provenance
from app.models.lifestyle import Activity, EaqiCategoryId

Confidence = Literal["insufficient", "low", "medium", "high"]
ImpactTopic = Literal["clothing", "outdoor", "air_quality", "health", "other"]


class _Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class HourWeatherCompact(_Camel):
    """Girdide camelCase kabul eden saatlik hava özeti (contracts.ts HourWeatherCompact)."""

    temperature: Optional[float] = None
    apparent_temperature: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    precipitation: Optional[float] = None


class SimulationInput(_Camel):
    """Kullanıcının senaryo girdileri. None = değiştirilmedi."""

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    temperature: Optional[float] = Field(default=None, ge=-60, le=60)
    wind_speed: Optional[float] = Field(default=None, ge=0, le=200)
    precipitation: Optional[float] = Field(default=None, ge=0, le=500)
    activity: Activity = "default"
    traffic_factor: Optional[float] = Field(default=None, ge=0, le=10)
    industry_factor: Optional[float] = Field(default=None, ge=0, le=10)


class Baseline(_Camel):
    """Senaryonun dayandığı canlı (model) veri; yalnızca bağlamdır."""

    data_time: Optional[str] = None
    weather: Optional[HourWeatherCompact] = None
    eaqi: Optional[float] = Field(default=None, ge=0, le=500)
    eaqi_category_id: Optional[EaqiCategoryId] = None


class LocalResult(_Camel):
    """/api/simulation yanıtının yalnızca kullandığımız alanları (esnek)."""

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="ignore"
    )

    effective_weather: Optional[HourWeatherCompact] = None
    outdoor_rating: Optional[str] = None
    outdoor_rating_tr: Optional[str] = None
    outdoor_reasons_tr: List[str] = Field(default_factory=list)
    clothing_tr: List[str] = Field(default_factory=list)
    pollution_scenario: None = None


class SimulationAnalysisRequest(_Camel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    contract_version: str
    language: Literal["tr"] = "tr"
    input: SimulationInput
    baseline: Baseline
    local_result: Optional[LocalResult] = None


# ── GPT'nin ürettiği kısım (Structured Outputs şeması) ──────────────────────
class GptImpact(BaseModel):
    topic: ImpactTopic
    textTr: str
    confidence: Confidence


class GptAnalysis(BaseModel):
    summaryTr: str
    impacts: List[GptImpact]
    assumptionsTr: List[str]
    uncertaintiesTr: List[str]
    recommendationsTr: List[str]


# ── Yanıt ───────────────────────────────────────────────────────────────────
class Generator(_Camel):
    provider: Literal["openai"] = "openai"
    model: str


class SimulationImpact(_Camel):
    topic: ImpactTopic
    text_tr: str
    confidence: Confidence


class SimulationAnalysisData(_Camel):
    contract_version: str
    generated_at: str
    input_echo: SimulationInput
    generator: Generator
    summary_tr: str
    impacts: List[SimulationImpact]
    assumptions_tr: List[str]
    uncertainties_tr: List[str]
    recommendations_tr: List[str]
    numbers_verified: bool
    disclaimer_tr: str
    provenance: List[Provenance]


class SimulationAnalysisResponse(_Camel):
    ok: bool
    data: Optional[SimulationAnalysisData] = None
    error: Optional[ApiError] = None
    used_fallback: bool = False
