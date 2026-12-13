"""Sağlık rehberi Pydantic modelleri.

Alan adları src/lib/contracts.ts sözleşmesindeki (v0.1.0) HealthGuidance
yapısıyla eşleşir. Rehber statiktir; genel bilgilendirme amaçlıdır ve
tıbbi tavsiye değildir.
"""

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.common import CONTRACT_VERSION, ApiError

RiskGroupId = Literal["children", "elderly", "asthma", "heart_disease"]
EaqiCategoryId = Literal[
    "good", "fair", "moderate", "poor", "very_poor", "extremely_poor"
]


class HealthGuidanceItem(BaseModel):
    """Tek bir hassas grup için EAQI kategorisine göre genel öneri."""

    model_config = ConfigDict(populate_by_name=True)

    group: RiskGroupId
    label_tr: str = Field(serialization_alias="labelTr")
    advice_by_category: Dict[EaqiCategoryId, str] = Field(
        serialization_alias="adviceByCategory"
    )


class GuidanceReference(BaseModel):
    """Resmî genel bilgilendirme kaynağı (derin bağlantı değil, ana sayfa)."""

    title: str
    url: str


class HealthGuidanceData(BaseModel):
    """Ekran 4 — GET /api/health-guidance (sözleşmedeki HealthGuidance)."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    items: List[HealthGuidanceItem]
    references: List[GuidanceReference]
    disclaimer_tr: str = Field(serialization_alias="disclaimerTr")


class HealthGuidanceResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı (sağlık rehberi için)."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[HealthGuidanceData] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")
