"""Hava kalitesi Pydantic modelleri.

Alan adları src/lib/contracts.ts içindeki paylaşılan TypeScript sözleşmesinin
(v0.1.0) JSON anahtarlarıyla birebir eşleşecek şekilde serialization_alias
ile tanımlanmıştır. Eksik değerler daima null'dur; asla 0 veya uydurma bir
sayı kullanılmaz. Ortak tipler app.models.common içindedir.
"""

from typing import List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from app.models.common import (
    CONTRACT_VERSION,
    ApiError,
    Coordinates,
    LocationData,
    Provenance,
)
from app.models.weather import CurrentWeatherPoint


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


class AirCurrentData(BaseModel):
    """Ekran 1 verisi (kısmi AirQualitySnapshot): güncel durum + son 24 saat.

    ``weather`` alanı, /api/weather/current servisinden beslenen güncel
    meteoroloji noktasını taşır (sözleşmedeki WeatherPoint yapısı).
    """

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    location: LocationData
    aqi_standard: Literal["EU_AQI"] = Field(default="EU_AQI", serialization_alias="aqiStandard")
    units: Units
    current: AirPoint
    last_24h: List[AirPoint] = Field(serialization_alias="last24h")
    weather: List[CurrentWeatherPoint] = Field(default_factory=list)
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


class ForecastPoint(AirPoint):
    """Sözleşmedeki ForecastPoint: AirPoint + kategori + hava durumu.

    ``category`` bu aşamada null'dur (sınıflandırma eşikleri üretilmedi);
    ``weather`` saatlik tahmin meteorolojisi henüz entegre olmadığından
    null'dur.
    """

    model_config = ConfigDict(populate_by_name=True)

    category: Optional[str] = None
    weather: Optional[CurrentWeatherPoint] = None


class AirQualityForecastData(BaseModel):
    """Ekran 5 — GET /api/air/forecast (sözleşmedeki AirQualityForecast)."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    location: LocationData
    aqi_standard: Literal["EU_AQI"] = Field(
        default="EU_AQI", serialization_alias="aqiStandard"
    )
    units: Units
    hourly: List[ForecastPoint]
    plain_summary_tr: str = Field(serialization_alias="plainSummaryTr")
    quality: DataQuality
    provenance: List[Provenance]


class AirQualityResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı: data yalnızca error null iken doludur."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[
        Union[AirCurrentData, AirHistoryData, AirQualityForecastData]
    ] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")
