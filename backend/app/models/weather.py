"""Meteoroloji Pydantic modelleri.

Alan adları src/lib/contracts.ts sözleşmesindeki (v0.1.0) WeatherPoint ve
Units yapılarıyla eşleşir. Eksik değerler daima null'dur; sıfırla doldurma
yapılmaz.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.common import (
    CONTRACT_VERSION,
    ApiError,
    LocationData,
    Provenance,
)

# Open-Meteo Forecast API alan adları -> sözleşme alan adları
_FIELD_MAP = {
    "temperature_2m": "temperature",
    "relative_humidity_2m": "humidity",
    "wind_speed_10m": "wind_speed",
    "wind_direction_10m": "wind_direction",
    "precipitation": "precipitation",
}


class CurrentWeatherPoint(BaseModel):
    """Güncel meteoroloji gözlemi (sözleşmedeki WeatherPoint yapısı).

    Bu aşamada istenmeyen alanlar (pressure, boundaryLayerHeight) null'dur.
    """

    model_config = ConfigDict(populate_by_name=True)

    time: str
    temperature: Optional[float] = None
    apparent_temperature: Optional[float] = Field(
        default=None, serialization_alias="apparentTemperature"
    )
    wind_speed: Optional[float] = Field(default=None, serialization_alias="windSpeed")
    wind_direction: Optional[float] = Field(
        default=None, serialization_alias="windDirection"
    )
    humidity: Optional[float] = None
    pressure: Optional[float] = None
    boundary_layer_height: Optional[float] = Field(
        default=None, serialization_alias="boundaryLayerHeight"
    )
    precipitation: Optional[float] = None


class WeatherUnits(BaseModel):
    """Sözleşmedeki Units yapısının meteoroloji alt kümesi."""

    model_config = ConfigDict(populate_by_name=True)

    temperature: str = "°C"
    apparent_temperature: str = Field(
        default="°C", serialization_alias="apparentTemperature"
    )
    wind_speed: str = Field(default="km/h", serialization_alias="windSpeed")
    wind_direction: str = Field(default="°", serialization_alias="windDirection")
    humidity: str = "%"
    pressure: str = "hPa"
    boundary_layer_height: str = Field(
        default="m", serialization_alias="boundaryLayerHeight"
    )
    precipitation: str = "mm"


class WeatherCurrentData(BaseModel):
    """Karabük için güncel meteoroloji verisi."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    location: LocationData
    units: WeatherUnits
    current: CurrentWeatherPoint
    provenance: List[Provenance]


class WeatherResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı (meteoroloji verisi için)."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[WeatherCurrentData] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")
