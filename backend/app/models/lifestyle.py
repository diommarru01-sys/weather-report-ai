"""Yaşam tarzı, bölge karşılaştırma ve simülasyon Pydantic modelleri.

Alan adları mevcut sözleşme yaklaşımıyla (camelCase JSON anahtarları,
ApiResponse zarfı) uyumludur. Simülasyon sonuçları her zaman
``origin: "simulation"`` provenance'ı ile etiketlenir; gerçek ölçüm
değildir.
"""

from typing import List, Literal, Optional, Union

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.models.air_quality import AirPoint
from app.models.common import CONTRACT_VERSION, ApiError, Coordinates, LocationData, Provenance
from app.models.weather import CurrentWeatherPoint

EaqiCategoryId = Literal[
    "good", "fair", "moderate", "poor", "very_poor", "extremely_poor"
]
OutdoorRating = Literal["suitable", "caution", "unsuitable", "insufficient_data"]
Activity = Literal["default", "walking", "running", "cycling"]

RATING_TR = {
    "suitable": "Uygun",
    "caution": "Dikkatli",
    "unsuitable": "Uygun değil",
    "insufficient_data": "Veri yetersiz",
}


class HourWeatherCompact(BaseModel):
    """Saatlik meteoroloji özeti (sözleşmedki WeatherPoint alt kümesi)."""

    model_config = ConfigDict(populate_by_name=True)

    temperature: Optional[float] = None
    apparent_temperature: Optional[float] = Field(
        default=None, serialization_alias="apparentTemperature"
    )
    wind_speed: Optional[float] = Field(default=None, serialization_alias="windSpeed")
    wind_direction: Optional[float] = Field(
        default=None, serialization_alias="windDirection"
    )
    precipitation: Optional[float] = None


class LifestyleCurrentData(BaseModel):
    """GET /api/lifestyle/current — otomatik günlük yaşam önerileri."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    location: LocationData
    weather: CurrentWeatherPoint
    air_quality: AirPoint = Field(serialization_alias="airQuality")
    eaqi_category_id: Optional[EaqiCategoryId] = Field(
        default=None, serialization_alias="eaqiCategoryId"
    )
    eaqi_category_label_tr: Optional[str] = Field(
        default=None, serialization_alias="eaqiCategoryLabelTr"
    )
    clothing_tr: List[str] = Field(default_factory=list, serialization_alias="clothingTr")
    outdoor_warning_tr: str = Field(serialization_alias="outdoorWarningTr")
    notes_tr: List[str] = Field(default_factory=list, serialization_alias="notesTr")
    provenance: List[Provenance]


class OutdoorHourPoint(BaseModel):
    """Önümüzdeki bir saat için dışarı çıkma değerlendirmesi."""

    model_config = ConfigDict(populate_by_name=True)

    time: str
    eaqi: Optional[float] = None
    category_id: Optional[EaqiCategoryId] = Field(
        default=None, serialization_alias="categoryId"
    )
    category_label_tr: Optional[str] = Field(
        default=None, serialization_alias="categoryLabelTr"
    )
    rating: OutdoorRating
    rating_tr: str = Field(serialization_alias="ratingTr")
    reasons_tr: List[str] = Field(default_factory=list, serialization_alias="reasonsTr")
    weather: HourWeatherCompact


class OutdoorHoursData(BaseModel):
    """GET /api/lifestyle/outdoor-hours — en uygun dışarı çıkma saatleri."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    activity: Activity
    hours: List[OutdoorHourPoint]
    suitable_hours: List[str] = Field(default_factory=list, serialization_alias="suitableHours")
    unsuitable_hours: List[str] = Field(default_factory=list, serialization_alias="unsuitableHours")
    has_suitable_hour: bool = Field(serialization_alias="hasSuitableHour")
    none_suitable_note_tr: Optional[str] = Field(
        default=None, serialization_alias="noneSuitableNoteTr"
    )
    provenance: List[Provenance]


class SimulationRequest(BaseModel):
    """POST /api/simulation — kullanıcı tarafından değiştirilebilir koşullar.

    PM2.5 veya AQI değeri elle girilemez; kirlilik senaryosu motor
    desteklemediği sürece hesaplanmaz. Alan adları girdide hem camelCase
    hem snake_case kabul edilir; bilinmeyen alanlar doğrulama hatası
    verir (422). ``districtId`` geriye dönük uyumlu isteğe bağlı alandır:
    verilirse seçili ilçenin meteorolojik başlangıç verileri kullanılır;
    verilmezse Karabük Merkez davranışı sürer.
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    temperature: Optional[float] = Field(default=None, ge=-60, le=60)
    wind_speed: Optional[float] = Field(
        default=None,
        ge=0,
        le=200,
        validation_alias=AliasChoices("wind_speed", "windSpeed"),
        serialization_alias="windSpeed",
    )
    precipitation: Optional[float] = Field(default=None, ge=0, le=500)
    traffic_factor: Optional[float] = Field(
        default=None,
        ge=0,
        le=10,
        validation_alias=AliasChoices("traffic_factor", "trafficFactor"),
        serialization_alias="trafficFactor",
    )
    industry_factor: Optional[float] = Field(
        default=None,
        ge=0,
        le=10,
        validation_alias=AliasChoices("industry_factor", "industryFactor"),
        serialization_alias="industryFactor",
    )
    # /api/regions/compare ilçe kimlikleriyle aynı; bilinmeyen → 422.
    district_id: Optional[Literal[
        "karabuk-merkez", "safranbolu", "yenice", "eskipazar", "eflani", "ovacik"
    ]] = Field(
        default=None,
        validation_alias=AliasChoices("district_id", "districtId"),
        serialization_alias="districtId",
    )


class SimulationResultData(BaseModel):
    """POST /api/simulation sonucu — simülasyon olarak etiketlenir."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    base_data_time: str = Field(serialization_alias="baseDataTime")
    base_data_note_tr: str = Field(serialization_alias="baseDataNoteTr")
    effective_weather: HourWeatherCompact = Field(
        serialization_alias="effectiveWeather"
    )
    clothing_tr: List[str] = Field(default_factory=list, serialization_alias="clothingTr")
    outdoor_rating: OutdoorRating = Field(serialization_alias="outdoorRating")
    outdoor_rating_tr: str = Field(serialization_alias="outdoorRatingTr")
    outdoor_reasons_tr: List[str] = Field(
        default_factory=list, serialization_alias="outdoorReasonsTr"
    )
    # Kirlilik senaryosu: AI motoru desteklemediği sürece null'dur.
    pollution_scenario: None = Field(
        default=None, serialization_alias="pollutionScenario"
    )
    pollution_scenario_note_tr: str = Field(
        serialization_alias="pollutionScenarioNoteTr"
    )
    provenance: List[Provenance]


class RegionWeatherSummary(BaseModel):
    """İlçe karşılaştırması için meteoroloji özeti."""

    model_config = ConfigDict(populate_by_name=True)

    temperature: Optional[float] = None
    apparent_temperature: Optional[float] = Field(
        default=None, serialization_alias="apparentTemperature"
    )
    wind_speed: Optional[float] = Field(default=None, serialization_alias="windSpeed")
    wind_direction: Optional[float] = Field(
        default=None, serialization_alias="windDirection"
    )
    precipitation: Optional[float] = None
    # Mevcut Open-Meteo verisinden (relative_humidity_2m) alınır; yoksa null.
    humidity: Optional[float] = None


class RegionData(BaseModel):
    """Tek bir ilçenin karşılaştırma verisi."""

    model_config = ConfigDict(populate_by_name=True)

    id: str
    name_tr: str = Field(serialization_alias="nameTr")
    coordinates: Coordinates
    data_available: bool = Field(serialization_alias="dataAvailable")
    current: Optional[AirPoint] = None
    eaqi_category_id: Optional[EaqiCategoryId] = Field(
        default=None, serialization_alias="eaqiCategoryId"
    )
    eaqi_category_label_tr: Optional[str] = Field(
        default=None, serialization_alias="eaqiCategoryLabelTr"
    )
    weather: Optional[RegionWeatherSummary] = None
    # Aynı Open-Meteo model hücresini paylaşan diğer ilçelerin adları.
    same_grid_with: List[str] = Field(default_factory=list, serialization_alias="sameGridWith")
    provenance: List[Provenance] = Field(default_factory=list)


class RegionComparisonData(BaseModel):
    """GET /api/regions/compare — Karabük ilçeleri karşılaştırması."""

    model_config = ConfigDict(populate_by_name=True)

    contract_version: str = Field(
        default=CONTRACT_VERSION, serialization_alias="contractVersion"
    )
    generated_at: str = Field(serialization_alias="generatedAt")
    regions: List[RegionData]
    note_tr: str = Field(serialization_alias="noteTr")
    provenance: List[Provenance] = Field(default_factory=list)


class LifestyleResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı (yaşam tarzı ve simülasyon)."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[
        Union[LifestyleCurrentData, OutdoorHoursData, SimulationResultData]
    ] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")


class RegionsResponse(BaseModel):
    """Sözleşmedeki ApiResponse zarfı (bölge karşılaştırması)."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    data: Optional[RegionComparisonData] = None
    error: Optional[ApiError] = None
    used_fallback: bool = Field(default=False, serialization_alias="usedFallback")
