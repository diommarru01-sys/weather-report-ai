"""Paylaşılan sözleşme tipleri.

Hava kalitesi ve meteoroloji modellerinin ortak kullandığı temel
sözleşme sınıfları (src/lib/contracts.ts v0.1.0). İki model dosyasının
birbirini import etmesiyle döngü oluşmaması için burada tutulur.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "0.1.0"


class Coordinates(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    lat: float
    lon: float
    elevation_m: Optional[float] = Field(default=None, serialization_alias="elevationM")


class Provenance(BaseModel):
    """Verinin nereden geldiğini ve ne tür veri olduğunu açıkça belgeler."""

    model_config = ConfigDict(populate_by_name=True)

    origin: Literal["measurement", "model", "forecast", "fallback", "simulation"]
    source: str
    source_url: Optional[str] = Field(default=None, serialization_alias="sourceUrl")
    fetched_at: str = Field(serialization_alias="fetchedAt")
    spatial_resolution_km: Optional[float] = Field(
        default=None, serialization_alias="spatialResolutionKm"
    )
    note: Optional[str] = None


class LocationData(BaseModel):
    name: str
    coordinates: Coordinates


class ApiError(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    code: Literal[
        "UPSTREAM_UNAVAILABLE", "INVALID_DATA", "INSUFFICIENT_DATA", "INTERNAL"
    ]
    message_tr: str = Field(serialization_alias="messageTr")
