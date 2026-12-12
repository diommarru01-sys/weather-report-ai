"""Hava kalitesi Pydantic modelleri.

Alan adları src/lib/contracts.ts içindeki paylaşılan TypeScript sözleşmesinin
(v0.1.0) JSON anahtarlarıyla birebir eşleşecek şekilde serialization_alias
ile tanımlanmıştır. Eksik değerler daima null'dur; asla 0 veya uydurma bir
sayı kullanılmaz.
"""

from typing import List, Literal, Optional, Union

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


class DataQuality(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    completeness: float
    expected_points: int = Field(serialization_alias="expectedPoints")
    present_points: int = Field(serialization_alias="presentPoints")
    missing: List[str]
    invalid_values_dropped: int = Field(serialization_alias="invalidValuesDropped")
    warnings: List[str]


class AirPoint(BaseModel):
    time: str
    pm2_5: Optional[float] = None
    pm10: Optional[float] = None
    no2: Optional[float] = None
    so2: Optional[float] = None
    co: Optional[float] = None
    o3: Optional[float] = None
    eaqi: Optional[float] = None


class Units(BaseModel):
    """Sözleşmedeki Units yapısı; birimler veriyle birlikte taşınır."""

    model_config = ConfigDict(populate_by_name=True)

    pm2_5: str = "μg/m³"
    pm10: str = "μg/m³"
    no2: str = "μg/m³"
    so2: str = "μg/m³"
    co: str = "μg/m³"
    o3: str = "μg/m³"
    temperature: str = "°C"
    wind_speed: str = Field(default="km/h", serialization_alias="windSpeed")
    wind_direction: str = Field(default="°", serialization_alias="windDirection")
    humidity: str = "%"
    pressure: str = "hPa"
    boundary_layer_height: str = Field(
        default="m", serialization_alias="boundaryLayerHeight"
    )
    precipitation: str = "mm"


class LocationData(BaseModel):
    name: str
    coordinates: Coordinates


class AirCurrentData(BaseModel):
    """Ekran 1 verisi (kısmi AirQualitySnapshot): güncel durum + son 24 saat."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    location: LocationData
    aqi_standard: Literal["EU_AQI"] = Field(default="EU_AQI", serialization_alias="aqiStandard")
    units: Units
    current: AirPoint
    last_24h: List[AirPoint] = Field(serialization_alias="last24h")
    quality: DataQuality
    provenance: List[Provenance]


class AirHistoryData(BaseModel):
    """Geçmiş saatlik hava kalitesi serisi (Open-Meteo / CAMS model verisi).

    Kronolojik sıradadır; eksik değerler null'dur. Mevcut sözleşme
    alanlarını (AirPoint, Units, DataQuality, Provenance) yeniden kullanır.
    """

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    location: LocationData
    aqi_standard: Literal["EU_AQI"] = Field(
        default="EU_AQI", serialization_alias="aqiStandard"
    )
    start_date: str = Field(serialization_alias="startDate")
    end_date: str = Field(serialization_alias="endDate")
    units: Units
    hourly: List[AirPoint]
    quality: DataQuality
    provenance: List[Provenance]


class ApiError(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    code: Literal[
        "UPSTREAM_UNAVAILABLE", "INVALID_DATA", "INSUFFICIENT_DATA", "INTERNAL"
    ]
    message_tr: str = Field(serialization_alias="messageTr")


class AirQualityResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı: data yalnızca error null iken doludur."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[Union[AirCurrentData, AirHistoryData]] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")
