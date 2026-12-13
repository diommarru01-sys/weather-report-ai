"""Deterministik senaryo değerlendirmesi (GPT'den bağımsız).

Bilimsel temel (doğrulanmış kurallar):
- Avrupa Çevre Ajansı'nın (EEA) Avrupa Hava Kalitesi Endeksi (EAQI),
  kirleticilerin STANDART ORTALAMA SÜRELERİYLE hesaplanır: PM2.5 ve PM10
  için 24 saatlik kayan ortalama; NO2, SO2 ve O3 için saatlik ortalama.
  CO mevcut EEA endeksinde kirletici olarak yer almaz.
- Kullanıcının senaryodaki TEK SAATLİK kirletici değerleri bu ortalamaların
  yerine kullanılamaz; bu nedenle manuel kirletici varken doğrulanmış bir
  senaryo EAQI'si hesaplanmaz (null + açıklayıcı metin).

Deneysel gösterge (scenarioIndicator):
- Manuel kirletici değerlerini (boşsa canlı model değerlerini) EEA'nın
  kirletici bazındaki konsantrasyon bantlarına yerleştirir ve en kötü
  bandı seçer. Deterministiktir ve manuel değişimlere tepki verir; ancak
  gerçek bir EAQI hesabı DEĞİLDİR (isEaqi=false), sağlık riski veya tahmin
  sunmaz ve EAQI kategorileriyle karıştırılmamalıdır.

Kaynak bantlar (µg/m³) — EEA European Air Quality Index kirletici eşikleri:
  pm2_5: 10/20/30/60/100   (24 saatlik ortalama)
  pm10:  20/40/50/100/150  (24 saatlik ortalama)
  no2:   40/90/120/230/340 (saatlik)
  so2:   100/200/350/500/750 (saatlik)
  o3:    50/100/140/180/240  (saatlik)
CO endekste olmadığından göstergeye dahil edilmez.
"""

from datetime import datetime, timezone
from typing import Optional

from app.models.common import CONTRACT_VERSION, Provenance
from app.models.scenario_assessment import (
    ScenarioAssessmentData,
)
from app.models.simulation_analysis import (
    EXPERIMENTAL_LEVELS_TR,
    Baseline,
    ScenarioIndicator,
    SimulationInput,
)
from app.services.lifestyle import eaqi_category

# EEA EAQI kirletici bant üst sınırları (µg/m³); bant i = eşiklerden
# küçük/eşit ilk index. CO mevcut EEA endeksinde yoktur.
_EAQI_POLLUTANT_THRESHOLDS = {
    "pm2_5": (10.0, 20.0, 30.0, 60.0, 100.0),
    "pm10": (20.0, 40.0, 50.0, 100.0, 150.0),
    "no2": (40.0, 90.0, 120.0, 230.0, 340.0),
    "so2": (100.0, 200.0, 350.0, 500.0, 750.0),
    "o3": (50.0, 100.0, 140.0, 180.0, 240.0),
}

# Bant alt sınırları (endeks ölçeğinde 0-100); EAQI DEĞERİ değil, deneysel
# göstergenin ölçeğidir.
_BAND_LOWER = (0.0, 20.0, 40.0, 60.0, 80.0, 100.0)

_POLLUTANT_FIELDS = ("pm2_5", "pm10", "no2", "so2", "co", "o3")

_METHOD_NO_MANUAL_LIVE = (
    "Kullanıcı hiçbir kirletici değerini değiştirmedi; geçerli EAQI olarak "
    "canlı Open-Meteo model değeri (standart ortalama süreleriyle "
    "hesaplanmış) kullanıldı."
)
_METHOD_NO_MANUAL_NO_LIVE = (
    "Kullanıcı kirletici değerini değiştirmedi ancak canlı model EAQI değeri "
    "yok; doğrulanmış senaryo EAQI'si hesaplanamadı."
)
_METHOD_MANUAL = (
    "EAQI, kirleticilerin standart ortalama süreleriyle hesaplanır "
    "(PM2.5/PM10: 24 saatlik kayan ortalama; NO2/SO2/O3: saatlik ortalama). "
    "Kullanıcının senaryodaki tek saatlik değerleri bu ortalamaların yerine "
    "geçemez; bu nedenle doğrulanmış bir senaryo EAQI'si hesaplanmadı ve "
    "tek saatlik değerle EAQI taklidi yapılmadı."
)

_INDICATOR_METHOD = (
    "Deneysel göstergede manuel kirletici değerleri (boş bırakılanlar için "
    "canlı model değerleri) EEA'nın kirletici bazındaki konsantrasyon "
    "bantlarına, gerekli ortalama sürelerinin yerine geçiyormuş gibi "
    "yerleştirilmiş ve en kötü bant alınmıştır. Bu bir EAQI hesabı değildir; "
    "sağlık riski veya tahmin sunmaz. CO, mevcut EEA endeksinde "
    "yer almadığından göstergeye dahil edilmedi."
)


def _band_level(pollutant: str, value: float) -> int:
    """Değeri kirleticinin EEA bant tablosuna yerleştirir (0-5)."""
    thresholds = _EAQI_POLLUTANT_THRESHOLDS[pollutant]
    for index, threshold in enumerate(thresholds):
        if value <= threshold:
            return index
    return 5


def _indicator(input_data: SimulationInput, baseline: Baseline) -> ScenarioIndicator:
    """Deneysel senaryo göstergesi (deterministik; EAQI değildir)."""
    levels: dict[str, int] = {}
    worst_pollutant: Optional[str] = None
    worst_level = -1
    for pollutant in _EAQI_POLLUTANT_THRESHOLDS:
        value = getattr(input_data, pollutant)
        if value is None and baseline.pollutants is not None:
            value = getattr(baseline.pollutants, pollutant)
        if value is None:
            continue  # veri yoksa uydurma yapılmaz
        level = _band_level(pollutant, value)
        levels[pollutant] = level
        if level > worst_level:
            worst_level = level
            worst_pollutant = pollutant

    available = bool(levels)
    if not available:
        return ScenarioIndicator(
            available=False,
            level=0,
            level_tr=EXPERIMENTAL_LEVELS_TR[0],
            value=None,
            worst_pollutant=None,
            pollutant_levels={},
            method_tr=_INDICATOR_METHOD + " Kirletici verisi bulunmadığından "
            "gösterge hesaplanamadı.",
        )
    return ScenarioIndicator(
        available=True,
        level=worst_level,
        level_tr=EXPERIMENTAL_LEVELS_TR[worst_level],
        value=_BAND_LOWER[worst_level],
        worst_pollutant=worst_pollutant,
        pollutant_levels=levels,
        method_tr=_INDICATOR_METHOD,
    )


def assess_scenario(
    input_data: SimulationInput, baseline: Baseline
) -> ScenarioAssessmentData:
    """Deterministik senaryo değerlendirmesi; GPT'ye ihtiyaç duymaz."""
    manual_values = [
        getattr(input_data, field) for field in _POLLUTANT_FIELDS
    ]
    any_manual = any(value is not None for value in manual_values)

    if not any_manual:
        # Kirletici değiştirilmedi → canlı model EAQI'si geçerli EAQI'dir.
        if baseline.eaqi is not None:
            category = eaqi_category(baseline.eaqi)
            scenario_eaqi: Optional[float] = baseline.eaqi
            category_id: Optional[str] = category[0] if category else None
            method = _METHOD_NO_MANUAL_LIVE
        else:
            scenario_eaqi = None
            category_id = None
            method = _METHOD_NO_MANUAL_NO_LIVE
    else:
        # Tek saatlik senaryo değerleri gerekli ortalama sürelerinin yerine
        # konamaz → doğrulanmış EAQI hesaplanmaz (sahte değer üretilmez).
        scenario_eaqi = None
        category_id = None
        method = _METHOD_MANUAL

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return ScenarioAssessmentData(
        contract_version=CONTRACT_VERSION,
        generated_at=now,
        input_echo=input_data,
        scenario_eaqi=scenario_eaqi,
        scenario_eaqi_category_id=category_id,
        scenario_eaqi_method_tr=method,
        scenario_indicator=_indicator(input_data, baseline),
        provenance=[
            Provenance(
                origin="simulation",
                source="NEFES AI deterministik senaryo değerlendirmesi",
                fetched_at=now,
                note="Kullanıcı senaryosuna dayanır; gerçek ölçüm veya tahmin "
                "değildir. Deneysel gösterge EAQI değildir.",
            )
        ],
    )
