"""POST /api/simulation/analyze sözleşmesi (feature/frontend @5d595af, 13 değişkenli v2).

Alan adları src/lib/contracts.ts'deki SimulationInput /
SimulationAnalysisRequest / SimulationAnalysisResponse tiplerinden birebir
alınmıştır (camelCase JSON). Kirleticiler mevcut AirPoint adlarını kullanır;
`pm2_5` için to_camel üreteci "pm25" üreteceğinden AÇIK alias verilir.

Kurallar (docs/simulation-analyze-contract.md):
- input'un 13 sayısal alanı + activity her istekte bulunur; `null` =
  kullanıcı değiştirmedi (canlı baseline geçerli), `0` geçerli değerdir.
- Aralık dışı/NaN → 422; bilinmeyen alan → 422 (extra="forbid").
- baseline ve localResult GÜVENİLMEYEN istemci verisidir; yalnızca bağlam
  olarak GPT'ye iletilir, resmî ölçüm gibi sunulmaz.
"""

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.models.common import ApiError, Coordinates, Provenance
from app.models.lifestyle import Activity, EaqiCategoryId

Confidence = Literal["insufficient", "low", "medium", "high"]
ImpactTopic = Literal["clothing", "outdoor", "air_quality", "health", "other"]

# Sözleşmedeki altı ilçe kimliği (backend'in güvenilir listesiyle aynı).
DistrictId = Literal[
    "karabuk-merkez", "safranbolu", "yenice", "eskipazar", "eflani", "ovacik"
]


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
    """Kullanıcının senaryo girdileri (13 sayısal + etkinlik).

    None = kullanıcı değiştirmedi (canlı baseline değeri geçerli);
    0 geçerli bir değerdir ve null ile karıştırılmamalıdır.
    """

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    # meteoroloji
    temperature: Optional[float] = Field(default=None, ge=-60, le=60)
    humidity: Optional[float] = Field(default=None, ge=0, le=100)
    wind_speed: Optional[float] = Field(default=None, ge=0, le=200)
    wind_direction: Optional[float] = Field(default=None, ge=0, le=360)
    precipitation: Optional[float] = Field(default=None, ge=0, le=500)
    # kirleticiler (µg/m³) — kullanıcı varsayımı; ölçüm/tahmin DEĞİL.
    # pm2_5: to_camel "pm25" üretir; sözleşmedeki JSON adı "pm2_5" olduğu
    # için açık alias zorunludur.
    pm2_5: Optional[float] = Field(default=None, ge=0, le=1000, alias="pm2_5")
    pm10: Optional[float] = Field(default=None, ge=0, le=2000)
    no2: Optional[float] = Field(default=None, ge=0, le=2000)
    so2: Optional[float] = Field(default=None, ge=0, le=2000)
    co: Optional[float] = Field(default=None, ge=0, le=50000)
    o3: Optional[float] = Field(default=None, ge=0, le=1000)
    # kullanıcı varsayımı (0–10 ölçeği); kirlilik hesaplamaz
    traffic_factor: Optional[float] = Field(default=None, ge=0, le=10)
    industry_factor: Optional[float] = Field(default=None, ge=0, le=10)
    # zorunlu (sözleşme: activity her istekte bulunur)
    activity: Activity


class BaselinePollutants(_Camel):
    """Canlı model kirletici değerleri (µg/m³); yoksa null.

    İstemciden geldiği için güvenilmez bağlamdır; yalnızca GPT'ye sayı
    uydurmaması için iletilir.
    """

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    pm2_5: Optional[float] = Field(default=None, ge=0, le=1000, alias="pm2_5")
    pm10: Optional[float] = Field(default=None, ge=0, le=2000)
    no2: Optional[float] = Field(default=None, ge=0, le=2000)
    so2: Optional[float] = Field(default=None, ge=0, le=2000)
    co: Optional[float] = Field(default=None, ge=0, le=50000)
    o3: Optional[float] = Field(default=None, ge=0, le=1000)


class Baseline(_Camel):
    """Senaryonun dayandığı canlı (model) veri; yalnızca bağlamdır.

    humidity ve pollutants v2 sözleşmesiyle eklendi (isteğe bağlı; eksikse
    null). Güvenilmez istemci verisi olarak ele alınır.
    """

    data_time: Optional[str] = None
    weather: Optional[HourWeatherCompact] = None
    humidity: Optional[float] = Field(default=None, ge=0, le=100)
    pollutants: Optional[BaselinePollutants] = None
    eaqi: Optional[float] = Field(default=None, ge=0, le=500)
    eaqi_category_id: Optional[EaqiCategoryId] = None


class LocalResult(_Camel):
    """/api/simulation yanıtının yalnızca kullandığımız alanları (esnek).

    Yalnızca 3 hava alanını yansıtır; güvenilmez istemci verisidir.
    """

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="ignore"
    )

    effective_weather: Optional[HourWeatherCompact] = None
    outdoor_rating: Optional[str] = None
    outdoor_rating_tr: Optional[str] = None
    outdoor_reasons_tr: List[str] = Field(default_factory=list)
    clothing_tr: List[str] = Field(default_factory=list)
    pollution_scenario: None = None


class DistrictRef(_Camel):
    """Hedef ilçe (v2 sözleşme): istemciden gelir, backend'in güvenilir
    ilçe listesiyle doğrulanır (API katmanında koordinat denetimi)."""

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    id: DistrictId
    name_tr: str
    coordinates: Coordinates
    same_grid_with: List[str] = Field(default_factory=list)


class DistrictEcho(_Camel):
    """Yanıttaki ilçe (sözleşme): yalnızca {id, nameTr}."""

    id: DistrictId
    name_tr: str


class SimulationAnalysisRequest(_Camel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    contract_version: str
    language: Literal["tr"] = "tr"
    district: DistrictRef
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


# Deneysel gösterge seviyeleri — bilinçli olarak EAQI kategori adlarından
# (İyi/Makul/Orta/Kötü/Çok kötü/Aşırı kötü) FARKLI adlar kullanılır.
EXPERIMENTAL_LEVELS_TR = (
    "en düşük (deneysel)",
    "düşük (deneysel)",
    "yükselmiş (deneysel)",
    "yüksek (deneysel)",
    "çok yüksek (deneysel)",
    "aşırı yüksek (deneysel)",
)


class ScenarioIndicator(_Camel):
    """Deneysel senaryo göstergesi — gerçek EAQI DEĞİLDİR.

    Hesaplama: manuel kirletici değerleri (boşsa canlı model değerleri)
    EEA'nın kirletici bazındaki konsantrasyon bantlarına, gerekli ortalama
    sürelerinin yerine geçiyormuş gibi yerleştirilir ve en kötü bant
    seçilir. Bu bir EAQI hesabı değildir; sağlık riski veya tahmin değildir.
    """

    available: bool
    """0-5 arası deneysel seviye (0 en düşük). EAQI kategorisi değildir."""
    level: int = Field(ge=0, le=5)
    level_tr: str = Field(serialization_alias="levelTr")
    """0-100 ölçeğinde bant alt sınırı (20/40/60/80/100); EAQI değeri değildir."""
    value: Optional[float] = None
    worst_pollutant: Optional[str] = Field(default=None, serialization_alias="worstPollutant")
    """Kirletici bazında deneysel seviye (0-5)."""
    pollutant_levels: Dict[str, int] = Field(
        default_factory=dict, serialization_alias="pollutantLevels"
    )
    method_tr: str = Field(serialization_alias="methodTr")
    # Açık bayrak: bu gösterge EAQI değildir.
    is_eaqi: Literal[False] = Field(default=False, serialization_alias="isEaqi")


class SimulationImpact(_Camel):
    topic: ImpactTopic
    text_tr: str
    confidence: Confidence


class SimulationAnalysisData(_Camel):
    contract_version: str
    generated_at: str
    input_echo: SimulationInput
    """v2: isteğin ilçesi (doğrulanmış) {id, nameTr} olarak geri verilir."""
    district: Optional[DistrictEcho] = None
    generator: Generator
    summary_tr: str
    impacts: List[SimulationImpact]
    assumptions_tr: List[str]
    uncertainties_tr: List[str]
    recommendations_tr: List[str]
    numbers_verified: bool
    disclaimer_tr: str
    """Deterministik senaryo AQI değerlendirmesi (GPT'ten bağımsız)."""
    scenario_eaqi: Optional[float] = Field(default=None, serialization_alias="scenarioEaqi")
    scenario_eaqi_category_id: Optional[str] = Field(
        default=None, serialization_alias="scenarioEaqiCategoryId"
    )
    scenario_eaqi_method_tr: str = Field(
        default="", serialization_alias="scenarioEaqiMethodTr"
    )
    scenario_indicator: Optional[ScenarioIndicator] = Field(
        default=None, serialization_alias="scenarioIndicator"
    )
    provenance: List[Provenance]


class SimulationAnalysisResponse(_Camel):
    ok: bool
    data: Optional[SimulationAnalysisData] = None
    error: Optional[ApiError] = None
    used_fallback: bool = False
