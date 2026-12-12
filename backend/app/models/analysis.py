"""AI analiz ve raporlama Pydantic modelleri.

Alan adları src/lib/contracts.ts sözleşmesindeki (v0.1.0) SourceAnalysis,
PriorityList ve MunicipalReport yapılarıyla birebir eşleşir. Hipotez
puanları deneyseldir; bilimsel olarak doğrulanmış emisyon katkı payı
değildir.
"""

from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from app.models.air_quality import DataQuality
from app.models.common import CONTRACT_VERSION, ApiError, Provenance

SourceId = Literal["traffic", "heating", "industry", "waste", "unknown"]
Confidence = Literal["insufficient", "low", "medium", "high"]


class EvidenceItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    description_tr: str = Field(serialization_alias="descriptionTr")
    metrics: Dict[str, Union[float, int, str, None]] = Field(default_factory=dict)
    direction: Literal["supports", "weakens"]
    strength: float


class SourceHypothesis(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: SourceId
    label_tr: str = Field(serialization_alias="labelTr")
    score: Optional[float] = None
    confidence: Confidence
    evidence: List[EvidenceItem]
    alternatives_tr: List[str] = Field(serialization_alias="alternativesTr")
    missing_data_tr: List[str] = Field(serialization_alias="missingDataTr")


class CorrelationItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    pollutant: str
    variable: str
    r: Optional[float] = None
    n: int


class TemporalFeatures(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hourly_profile: Dict[str, List[Optional[float]]] = Field(
        serialization_alias="hourlyProfile"
    )
    weekday_mean: Dict[str, Optional[float]] = Field(
        default_factory=dict, serialization_alias="weekdayMean"
    )
    weekend_mean: Dict[str, Optional[float]] = Field(
        default_factory=dict, serialization_alias="weekendMean"
    )
    correlations: List[CorrelationItem] = Field(default_factory=list)
    dominant_wind_direction: Optional[float] = Field(
        default=None, serialization_alias="dominantWindDirection"
    )
    sample_hours: int = Field(serialization_alias="sampleHours")


class SourceAnalysisData(BaseModel):
    """Ekran 2 — GET /api/analysis/sources (sözleşmedeki SourceAnalysis)."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    disclaimer_tr: str = Field(serialization_alias="disclaimerTr")
    insufficient_data: bool = Field(serialization_alias="insufficientData")
    hypotheses: List[SourceHypothesis]
    features: TemporalFeatures
    quality: DataQuality
    provenance: List[Provenance]


class PriorityAction(BaseModel):
    """Ekran 3 — müdahale kartı (sözleşmedeki PriorityAction)."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    title_tr: str = Field(serialization_alias="titleTr")
    related_source: SourceId = Field(serialization_alias="relatedSource")
    horizon: Literal["immediate", "long_term"]
    evidence_strength: float = Field(serialization_alias="evidenceStrength")
    environmental_benefit_potential: float = Field(
        serialization_alias="environmentalBenefitPotential"
    )
    urgency: float
    feasibility: float
    priority_score: float = Field(serialization_alias="priorityScore")
    rationale_tr: str = Field(serialization_alias="rationaleTr")
    benefit_note_tr: str = Field(serialization_alias="benefitNoteTr")


class PriorityListData(BaseModel):
    """Ekran 3 — GET /api/analysis/priorities (sözleşmedeki PriorityList)."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    actions: List[PriorityAction]
    insufficient_data: bool = Field(serialization_alias="insufficientData")
    provenance: List[Provenance]


class ReportSection(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Literal[
        "current_status",
        "possible_sources",
        "evidence",
        "uncertainties",
        "priority_actions",
        "missing_data",
        "action_plan",
    ]
    title_tr: str = Field(serialization_alias="titleTr")
    body_tr: str = Field(serialization_alias="bodyTr")


class MunicipalReportData(BaseModel):
    """Ekran 6 — GET /api/report (sözleşmedeki MunicipalReport)."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    sections: List[ReportSection]
    generator: Literal["gemini", "template"]
    numbers_verified: bool = Field(serialization_alias="numbersVerified")
    disclaimer_tr: str = Field(serialization_alias="disclaimerTr")


class AnalysisResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı (analiz ve rapor verisi için)."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[
        Union[SourceAnalysisData, PriorityListData, MunicipalReportData]
    ] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")
