"""AI analiz motoru (karabuk_ai_engine) entegrasyon katmanı.

Mevcut AI motorunun fonksiyonlarını (analyze_pollution,
prioritize_interventions, generate_municipality_report,
classify_air_quality) yeniden kullanır; Open-Meteo verisini motorun
beklediği biçime dönüştürür.

Kurallar:
- Eksik kirletici değerleri 0 veya uydurma değerlerle DOLDURULMAZ;
  eksik veri içeren saatler analize katılmaz.
- CO, motorun ppm eşikleriyle uyumlu olacak şekilde μg/m³ → ppm'e
  dönüştürülür (25 °C, 1 atm: ppm = μg/m³ × 24.45 / 28.01 / 1000).
- Kaynak verisi her zaman "model" olarak işaretlenir.
"""

from __future__ import annotations

import math
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, List, Optional, Tuple

# AI ekibinin motoru depo kökündedir; backend içinden içe aktarılır.
# Motor yalnızca __main__ altında senaryo çalıştırır, import güvenlidir.
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

try:
    import karabuk_ai_engine
except Exception as _exc:  # motor bulunamaz/yüklenemezse kontrollü hata
    karabuk_ai_engine = None  # type: ignore[assignment]
    _ENGINE_IMPORT_ERROR = _exc

from app.core.cache import CacheResult, get_cached_air_current, get_cached_weather_hourly
from app.models.air_quality import AirCurrentData
from app.models.analysis import (
    CorrelationItem,
    EvidenceItem,
    PriorityAction,
    PriorityListData,
    ReportSection,
    SourceAnalysisData,
    SourceHypothesis,
    TemporalFeatures,
    MunicipalReportData,
)
from app.models.common import Provenance
from app.models.weather import CurrentWeatherPoint
from app.services.open_meteo import OpenMeteoAirQualityService
from app.services.weather import OpenMeteoWeatherService

# CO birim dönüşümü: μg/m³ → ppm (25 °C, 1 atm)
CO_UGM3_TO_PPM = 24.45 / 28.01 / 1000.0

# Motor kaynak anahtarları -> sözleşme kaynak kimlikleri
SOURCE_ID_MAP = {
    "trafik": "traffic",
    "isinma": "heating",
    "sanayi": "industry",
    "atik": "waste",
    "belirsiz": "unknown",
}
SOURCE_LABELS_TR = {
    "traffic": "Trafik",
    "heating": "Isınma",
    "industry": "Sanayi",
    "waste": "Atık",
    "unknown": "Belirsiz kaynaklar",
}
CONFIDENCE_MAP = {"Yüksek": "high", "Orta": "medium", "Düşük": "low"}

# Motor ipucu metinleri -> hipotez eşlemesi (belirleyici anahtar kelimeler)
_CLUE_KEYWORDS = (
    ("egzoz", "traffic"),
    ("trafik", "traffic"),
    ("Düşük sıcaklık", "heating"),
    ("yanma gazı", "heating"),
    ("Sanayi", "industry"),
    ("Atık sahası", "waste"),
)

POLLUTANT_FIELDS = ("pm2_5", "pm10", "no2", "so2", "co", "o3")

DISCLAIMER_TR = (
    "Hipotez puanları deneysel ve açıklanabilir skorlardır; bilimsel olarak "
    "doğrulanmış emisyon katkı payları değildir. Bölgesel model verisi tek "
    "başına kesin kaynak tespiti için yeterli değildir."
)
MISSING_DATA_TR = [
    "Resmî istasyon ölçümleri (Ulusal Hava Kalitesi İzleme Ağı) henüz entegre edilmedi.",
    "Saatlik meteoroloji verisi yalnızca son 24 saati kapsıyor.",
]

URGENCY_BY_STATUS = {
    "Temiz": 0.2,
    "Orta": 0.4,
    "Dikkat": 0.6,
    "Kötü": 0.8,
    "Tehlikeli": 1.0,
}

# Önbellek fallback verisi kullanıldığında güven düzeyi bir kademe düşürülür.
_CONFIDENCE_DOWNGRADE = {"high": "medium", "medium": "low"}
STALE_ANALYSIS_WARNING = (
    "Analiz, önbellekteki eski veriyle yapıldı; sonuçlar güncel olmayabilir."
)


class AnalysisEngineError(Exception):
    """AI motoru yüklenemedi ya da hesaplama başarısız oldu."""


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=3))).isoformat(timespec="seconds")


def _clue_source(clue: str) -> str:
    for keyword, source_id in _CLUE_KEYWORDS:
        if keyword in clue:
            return source_id
    return "unknown"


def _mean(values: List[float]) -> Optional[float]:
    return sum(values) / len(values) if values else None


def _circular_mean_degrees(values: List[float]) -> Optional[float]:
    if not values:
        return None
    radians = [math.radians(v) for v in values]
    mean_sin = _mean([math.sin(r) for r in radians])
    mean_cos = _mean([math.cos(r) for r in radians])
    if mean_sin is None or mean_cos is None:
        return None
    return math.degrees(math.atan2(mean_sin, mean_cos)) % 360


def _fmt(value: Optional[float]) -> str:
    return f"{value:g}" if value is not None else "veri yok"


class AirAnalysisService:
    """Open-Meteo verisini AI motoruna bağlayan adaptör servis."""

    def __init__(
        self,
        air_service: OpenMeteoAirQualityService,
        weather_service: OpenMeteoWeatherService,
    ) -> None:
        self._air_service = air_service
        self._weather_service = weather_service

    # ── Veri toplama ve dönüşüm ───────────────────────────────────

    @staticmethod
    def build_engine_records(
        air: AirCurrentData, weather: List[CurrentWeatherPoint]
    ) -> list[dict[str, Any]]:
        """Hava kalitesi + meteoroloji verisini motor girişine dönüştürür.

        Kayıt, yalnızca her iki kaynakta da aynı saat için eksiksiz veri
        varsa üretilir; eksik kirletici/metoroloji değeri 0 ile doldurulmaz.
        CO μg/m³ → ppm'e çevrilir.
        """
        weather_by_time = {point.time: point for point in weather}
        records: list[dict[str, Any]] = []
        for point in air.last_24h:
            weather_point = weather_by_time.get(point.time)
            if weather_point is None:
                continue
            if weather_point.temperature is None or weather_point.wind_direction is None:
                continue
            if any(
                getattr(point, field) is None
                for field in ("pm2_5", "pm10", "no2", "so2", "co")
            ):
                continue
            local_time = datetime.fromisoformat(point.time)
            records.append(
                {
                    "hour": local_time.hour,
                    "is_weekend": local_time.weekday() >= 5,
                    "temp_c": weather_point.temperature,
                    "wind_from_deg": weather_point.wind_direction,
                    "pm25": point.pm2_5,
                    "pm10": point.pm10,
                    "no2": point.no2,
                    "so2": point.so2,
                    "co": point.co * CO_UGM3_TO_PPM,
                }
            )
        return records

    async def _collect(
        self,
    ) -> Tuple[CacheResult[AirCurrentData], CacheResult[List[CurrentWeatherPoint]], list[dict[str, Any]], bool]:
        """Paylaşılan önbellekten hava kalitesi + meteoroloji verisini alır.

        Diğer endpoint'lerle aynı önbellek girdilerini kullanır; böylece
        analiz ve rapor endpoint'leri dış veriyi tekrar tekrar çekmez.
        """
        air_result = await get_cached_air_current(self._air_service)
        weather_result = await get_cached_weather_hourly(self._weather_service)
        records = self.build_engine_records(air_result.value, weather_result.value)
        used_fallback = air_result.used_fallback or weather_result.used_fallback
        return air_result, weather_result, records, used_fallback

    def _require_engine(self) -> None:
        if karabuk_ai_engine is None:
            raise AnalysisEngineError(
                f"AI analiz motoru yüklenemedi: {_ENGINE_IMPORT_ERROR}"
            )

    def _provenance(self) -> List[Provenance]:
        """Kullanılan veri kümeleri başına bir provenance (air + weather)."""
        return [
            Provenance(
                origin="model",
                source="Open-Meteo Air Quality API (CAMS Europe)",
                fetched_at=_now_iso(),
                spatial_resolution_km=11.0,
                note="Bölgesel model analizi; istasyon ölçümü değildir.",
            ),
            Provenance(
                origin="model",
                source="Open-Meteo Forecast API",
                fetched_at=_now_iso(),
                note="Saatlik meteoroloji model verisi; istasyon ölçümü değildir.",
            ),
        ]

    def _insufficient_hypotheses(self) -> List[SourceHypothesis]:
        return [
            SourceHypothesis(
                id=source_id,
                label_tr=label,
                score=None,
                confidence="insufficient",
                evidence=[],
                alternatives_tr=[],
                missing_data_tr=MISSING_DATA_TR,
            )
            for source_id, label in SOURCE_LABELS_TR.items()
        ]

    def _build_features(
        self, air: AirCurrentData, weather: List[CurrentWeatherPoint], sample_hours: int
    ) -> TemporalFeatures:
        hourly_profile: dict[str, List[Optional[float]]] = {
            field: [None] * 24 for field in POLLUTANT_FIELDS
        }
        weekday_values: dict[str, List[float]] = {f: [] for f in POLLUTANT_FIELDS}
        weekend_values: dict[str, List[float]] = {f: [] for f in POLLUTANT_FIELDS}
        for point in air.last_24h:
            local_time = datetime.fromisoformat(point.time)
            target = weekend_values if local_time.weekday() >= 5 else weekday_values
            for field in POLLUTANT_FIELDS:
                value = getattr(point, field)
                if value is None:
                    continue
                if hourly_profile[field][local_time.hour] is None:
                    hourly_profile[field][local_time.hour] = value
                target[field].append(value)
        wind_values = [
            point.wind_direction for point in weather
            if point.wind_direction is not None
        ]
        return TemporalFeatures(
            hourly_profile=hourly_profile,
            weekday_mean={f: _mean(v) for f, v in weekday_values.items() if v},
            weekend_mean={f: _mean(v) for f, v in weekend_values.items() if v},
            correlations=[],  # bu aşamada hesaplanmıyor
            dominant_wind_direction=_circular_mean_degrees(wind_values),
            sample_hours=sample_hours,
        )

    # ── Ekran 2: Kaynak analizi ───────────────────────────────────

    async def get_source_analysis(self) -> Tuple[SourceAnalysisData, bool]:
        self._require_engine()
        air_result, weather_result, records, used_fallback = await self._collect()
        air = air_result.value
        weather = weather_result.value
        generated_at = _now_iso()
        quality = self._quality_with_stale_warning(air, used_fallback)

        if not records:
            return (
                SourceAnalysisData(
                    generated_at=generated_at,
                    disclaimer_tr=DISCLAIMER_TR,
                    insufficient_data=True,
                    hypotheses=self._insufficient_hypotheses(),
                    features=self._build_features(air, weather, 0),
                    quality=quality,
                    provenance=self._provenance(),
                ),
                used_fallback,
            )

        try:
            engine_analysis = karabuk_ai_engine.analyze_pollution(records)
        except Exception as exc:
            raise AnalysisEngineError("Kaynak analizi hesaplanamadı") from exc

        distribution: dict[str, int] = engine_analysis["distribution"]
        confidence = CONFIDENCE_MAP.get(engine_analysis["confidence"], "low")
        clues: list[str] = engine_analysis["clues"]

        hypotheses = []
        for tr_key, pct in distribution.items():
            source_id = SOURCE_ID_MAP[tr_key]
            evidence = [
                EvidenceItem(
                    id=f"clue-{index + 1}",
                    description_tr=clue,
                    metrics={},
                    direction="supports",
                    strength=0.6,
                )
                for index, clue in enumerate(clues)
                if _clue_source(clue) == source_id
            ]
            hypotheses.append(
                SourceHypothesis(
                    id=source_id,
                    label_tr=SOURCE_LABELS_TR[source_id],
                    score=round(pct / 100.0, 4),
                    confidence=confidence,
                    evidence=evidence,
                    alternatives_tr=[
                        "Aynı veriyle uyumlu diğer açıklamalar da mümkündür; "
                        "puanlar deneysel hipotez skorlarıdır."
                    ],
                    missing_data_tr=MISSING_DATA_TR,
                )
            )
        hypotheses.sort(key=lambda h: h.score if h.score is not None else -1, reverse=True)

        # Eski (fallback) veriyle hesaplandıysa güven düzeyini abartma.
        if used_fallback:
            for hypothesis in hypotheses:
                hypothesis.confidence = _CONFIDENCE_DOWNGRADE.get(
                    hypothesis.confidence, hypothesis.confidence
                )

        return (
            SourceAnalysisData(
                generated_at=generated_at,
                disclaimer_tr=DISCLAIMER_TR,
                insufficient_data=False,
                hypotheses=hypotheses,
                features=self._build_features(air, weather, len(records)),
                quality=quality,
                provenance=self._provenance(),
            ),
            used_fallback,
        )

    # ── Ekran 3: Öncelikli müdahaleler ────────────────────────────

    async def get_priorities(self) -> Tuple[PriorityListData, bool]:
        self._require_engine()
        air_result, weather_result, records, used_fallback = await self._collect()
        generated_at = _now_iso()

        if not records:
            return (
                PriorityListData(
                    generated_at=generated_at,
                    actions=[],
                    insufficient_data=True,
                    provenance=self._provenance(),
                ),
                used_fallback,
            )

        try:
            engine_analysis = karabuk_ai_engine.analyze_pollution(records)
            cards = karabuk_ai_engine.prioritize_interventions(engine_analysis)
            status_label = karabuk_ai_engine.classify_air_quality(records[-1])
        except Exception as exc:
            raise AnalysisEngineError("Müdahale önerileri hesaplanamadı") from exc

        distribution: dict[str, int] = engine_analysis["distribution"]
        confidence_tr: str = engine_analysis["confidence"]
        top_pct = max(distribution.values())
        urgency = URGENCY_BY_STATUS.get(status_label, 0.5)
        evidence_strength = min(1.0, top_pct / 100.0)

        actions: List[PriorityAction] = []
        for index, card in enumerate(cards):
            source_id = SOURCE_ID_MAP[card["kaynak"]]
            horizon = "immediate" if card["kolaylik"] == "Hemen yapılabilir" else "long_term"
            benefit = 0.8 if card["etki"] == "Yüksek" else 0.5
            feasibility = 0.9 if horizon == "immediate" else 0.4
            priority_score = round(
                0.35 * benefit + 0.25 * urgency + 0.25 * feasibility
                + 0.15 * evidence_strength,
                4,
            )
            actions.append(
                PriorityAction(
                    id=f"action-{index + 1}",
                    title_tr=card["baslik"],
                    related_source=source_id,
                    horizon=horizon,
                    evidence_strength=round(evidence_strength, 4),
                    environmental_benefit_potential=benefit,
                    urgency=urgency,
                    feasibility=feasibility,
                    priority_score=priority_score,
                    rationale_tr=(
                        f"{SOURCE_LABELS_TR[source_id]} kaynak hipotezi "
                        f"%{distribution.get(card['kaynak'], 0)} ağırlıkta "
                        f"(güven: {confidence_tr}). Etki: {card['etki']}, "
                        f"uygulanabilirlik: {card['kolaylik']}."
                    ),
                    benefit_note_tr=(
                        "Belirtilen fayda potansiyeldir; kesin yüzdesel "
                        "iyileşme taahhüdü içermez."
                    ),
                )
            )
        actions.sort(key=lambda a: a.priority_score, reverse=True)

        return (
            PriorityListData(
                generated_at=generated_at,
                actions=actions,
                insufficient_data=False,
                provenance=self._provenance(),
            ),
            used_fallback,
        )

    # ── Ekran 6: Belediye raporu ──────────────────────────────────

    async def get_report(self) -> Tuple[MunicipalReportData, bool]:
        self._require_engine()
        air_result, weather_result, records, used_fallback = await self._collect()
        air = air_result.value
        generated_at = _now_iso()

        if not records:
            sections = [
                ReportSection(
                    id="current_status",
                    title_tr="Mevcut Durum",
                    body_tr=(
                        "Karabük için analiz edilebilir yeterli hava kalitesi "
                        "verisi bulunamadı; kesin değerlendirme yapılmadı."
                    ),
                ),
                ReportSection(
                    id="missing_data",
                    title_tr="Eksik Veriler",
                    body_tr=" ".join(MISSING_DATA_TR),
                ),
                ReportSection(
                    id="action_plan",
                    title_tr="Eylem Planı",
                    body_tr=(
                        "Veri yetersiz olduğundan müdahale planı üretilmedi. "
                        "Veri akışı normale döndüğünde rapor yenilenebilir."
                    ),
                ),
            ]
            return (
                MunicipalReportData(
                    generated_at=generated_at,
                    sections=sections,
                    generator="template",
                    numbers_verified=True,
                    disclaimer_tr=self._report_disclaimer_tr(),
                ),
                used_fallback,
            )

        try:
            engine_analysis = karabuk_ai_engine.analyze_pollution(records)
            interventions = karabuk_ai_engine.prioritize_interventions(engine_analysis)
            status_label = karabuk_ai_engine.classify_air_quality(records[-1])
            report_text = karabuk_ai_engine.generate_municipality_report(
                "Karabük", status_label, engine_analysis, interventions
            )
        except Exception as exc:
            raise AnalysisEngineError("Belediye raporu üretilemedi") from exc

        current = air.current
        distribution: dict[str, int] = engine_analysis["distribution"]
        distribution_text = ", ".join(
            f"{SOURCE_LABELS_TR[SOURCE_ID_MAP[key]]} %{pct}"
            for key, pct in sorted(distribution.items(), key=lambda x: x[1], reverse=True)
        )
        uses_gemini = (
            karabuk_ai_engine.genai is not None
            and bool(os.getenv("GEMINI_API_KEY"))
        )

        sections = [
            ReportSection(
                id="current_status",
                title_tr="Mevcut Durum",
                body_tr=(
                    (f"Dikkat: Bu rapor önbellekteki eski veriyle üretildi; "
                     "güncel durumu yansıtmayabilir. " if used_fallback else "")
                    + f"Karabük'te hava kalitesi durumu: {status_label}. "
                    f"Güncel değerler — PM2.5: {_fmt(current.pm2_5)} μg/m³, "
                    f"PM10: {_fmt(current.pm10)} μg/m³, "
                    f"NO₂: {_fmt(current.no2)} μg/m³, "
                    f"SO₂: {_fmt(current.so2)} μg/m³, "
                    f"CO: {_fmt(current.co)} μg/m³, "
                    f"EAQI: {_fmt(current.eaqi)}. "
                    "Veriler Open-Meteo / CAMS bölgesel model analizidir; "
                    "istasyon ölçümü değildir."
                ),
            ),
            ReportSection(
                id="possible_sources",
                title_tr="Olası Kaynaklar",
                body_tr=(
                    f"Hipotez dağılımı (deneysel puanlar): {distribution_text}. "
                    f"Güven düzeyi: {engine_analysis['confidence']}. Bu paylar "
                    "bilimsel olarak doğrulanmış emisyon katkı payları değildir."
                ),
            ),
            ReportSection(
                id="evidence",
                title_tr="Kanıtlar",
                body_tr=" ".join(engine_analysis["clues"]),
            ),
            ReportSection(
                id="uncertainties",
                title_tr="Belirsizlikler",
                body_tr=(
                    "Analiz bölgesel model verisine dayanır; kesin kaynak tespiti "
                    "için resmî istasyon ölçümleri ve emisyon envanteri gerekir. "
                    "Eksik veri varsa güven düzeyi düşük tutulur."
                ),
            ),
            ReportSection(
                id="priority_actions",
                title_tr="Öncelikli Müdahaleler",
                body_tr="\n".join(
                    f"- {card['baslik']} (kaynak: {card['kaynak']}, "
                    f"etki: {card['etki']}, {card['kolaylik']})"
                    for card in interventions[:3]
                ),
            ),
            ReportSection(
                id="missing_data",
                title_tr="Eksik Veriler",
                body_tr=" ".join(MISSING_DATA_TR),
            ),
            ReportSection(
                id="action_plan",
                title_tr="Eylem Planı",
                body_tr=report_text,
            ),
        ]

        return (
            MunicipalReportData(
                generated_at=generated_at,
                sections=sections,
                generator="gemini" if uses_gemini else "template",
                numbers_verified=not uses_gemini,
                disclaimer_tr=self._report_disclaimer_tr(),
            ),
            used_fallback,
        )

    @staticmethod
    def _quality_with_stale_warning(air: AirCurrentData, used_fallback: bool):
        """Fallback kullanıldıysa veri eskiliğini quality.warnings'a ekler."""
        if not used_fallback:
            return air.quality
        return air.quality.model_copy(
            update={"warnings": list(air.quality.warnings) + [STALE_ANALYSIS_WARNING]}
        )

    @staticmethod
    def _report_disclaimer_tr() -> str:
        return (
            "Bu rapor Open-Meteo model verisine dayalı bir karar destek "
            "raporudur; resmî istasyon ölçümü değildir ve yasal bağlayıcılığı "
            "yoktur."
        )
