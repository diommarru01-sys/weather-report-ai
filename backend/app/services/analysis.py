"""AI analiz motoru (karabuk_ai_engine) entegrasyon katmanı.

Yeni AI motorunun fonksiyonlarını (analyze_hourly_patterns,
compute_source_attribution, determine_air_status,
build_interventions_and_groups, generate_municipality_report) yeniden
kullanır; Open-Meteo verisini motorun beklediği biçime dönüştürür ve
çıktıyı sözleşmedeki (contracts.ts) JSON yapısına eşler.

Kurallar:
- Analiz, sözleşmedeki ANALYSIS_WINDOW_DAYS (14 gün) penceresinde ve en az
  ANALYSIS_MIN_HOURS (168) eksiksiz saatle yapılır; altında güvenli sonuç
  üretilmez (insufficientData). Geleceğe ait tahmin saatleri gözlem sayılmaz.
- Eksik kirletici değerleri 0 veya uydurma değerlerle DOLDURULMAZ;
  eksik veri içeren saatler analize katılmaz. Motorun normalize_record'u
  eksik/NaN/sonsuz/negatif değerlerde varsayıl üretmez, hata verir.
- CO, motorun ppm eşikleriyle uyumlu olacak şekilde μg/m³ → ppm'e
  dönüştürülür (25 °C, 1 atm: ppm = μg/m³ × 24.45 / 28.01 / 1000).
- Kaynak verisi her zaman "model" olarak işaretlenir; hipotez skorları
  emisyon katkı payı değildir.
"""

from __future__ import annotations

import asyncio
import math
import os
import sys
from dataclasses import dataclass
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

from app.core.cache import get_cached_air_history, get_cached_weather_history
from app.core.config import settings
from app.models.air_quality import AirHistoryData, AirPoint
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

# Motor kanıt (evidence) metinleri -> hipotez eşlemesi. Yeni motorun
# kanıt cümlelerine göre belirlenmiştir; atık cümlesi hem "trafik" hem
# "atık" içerdiğinden waste anahtarları önce denencir.
_CLUE_KEYWORDS = (
    ("atık yakma", "waste"),
    ("lokal/atık", "waste"),
    ("Yoğun trafik", "traffic"),
    ("trafik", "traffic"),
    ("Düşük sıcaklık", "heating"),
    ("ısınma etkisi", "heating"),
    ("yanma gazı", "heating"),
    ("sanayi", "industry"),
    ("vadi koridoru", "industry"),
)

# Motor müdahale kartlarındaki kaynak görünen adları -> sözleşme kimlikleri
SOURCE_NAME_TO_ID = {
    "Trafik": "traffic",
    "Isınma": "heating",
    "Sanayi": "industry",
    "Atık": "waste",
    "Sensör / Veri": "unknown",
    "Genel İzleme": "unknown",
}

POLLUTANT_FIELDS = ("pm2_5", "pm10", "no2", "so2", "co", "o3")

# Sözleşme kuralları (src/lib/contracts.ts): analiz en az 168 eksiksiz
# saat ve önerilen 14 günlük pencere ister.
ANALYSIS_MIN_HOURS = 168
ANALYSIS_WINDOW_DAYS = 14

# Bir saatin analize katılması için eksiksiz olması gereken alanlar.
REQUIRED_POLLUTANT_FIELDS = ("pm2_5", "pm10", "no2", "so2", "co")

DISCLAIMER_TR = (
    "Hipotez puanları deneysel ve açıklanabilir skorlardır; bilimsel olarak "
    "doğrulanmış emisyon katkı payları değildir. Bölgesel model verisi tek "
    "başına kesin kaynak tespiti için yeterli değildir."
)
MISSING_DATA_TR = [
    "Resmî istasyon ölçümleri (Ulusal Hava Kalitesi İzleme Ağı) henüz entegre edilmedi.",
    "Analiz son 14 günlük pencereyle yapılır; güvenilir sonuç için en az "
    "168 eksiksiz saatlik kayıt gerekir.",
]

URGENCY_BY_STATUS = {
    # Yeni motorun determine_air_status seviyeleri (pencere ortalamasına göre)
    "İyi": 0.2,
    "Dikkat": 0.6,
    "Yüksek Risk": 1.0,
}

# Motor müdahale etiketleri -> fayda potansiyeli (sezgisel; kesin değer
# değildir, benefitNoteTr ile birlikte sunulur)
_BENEFIT_BY_LABEL = {
    "Hemen yapılabilir": 0.6,
    "Kısa vadeli": 0.7,
    "Rutin": 0.3,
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


@dataclass
class AnalysisWindow:
    """14 günlük analiz penceresi: birleştirilmiş, eksiksiz kayıtlar.

    ``air`` ham geçmiş seriyi (quality/provenance için), ``air_points`` ve
    ``weather_points`` şu ana kadarki saatleri, ``joined`` zaman damgasıyla
    eşleştirilmiş eksiksiz saat çiftlerini, ``records`` ise bunların motor
    girişine dönüştürülmüş hâlini taşır.
    """

    air: AirHistoryData
    air_points: List[AirPoint]
    weather_points: List[CurrentWeatherPoint]
    joined: List[Tuple[AirPoint, CurrentWeatherPoint]]
    records: List[dict[str, Any]]
    used_fallback: bool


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
    def join_series(
        points: List[AirPoint], weather: List[CurrentWeatherPoint]
    ) -> List[Tuple[AirPoint, CurrentWeatherPoint]]:
        """İki seriyi zaman damgasına göre birleştirir.

        Yalnızca gerekli alanları (kirleticiler + sıcaklık + rüzgâr yönü)
        eksiksiz olan saatler döner; eksik değer 0 veya varsayılanla
        doldurulmaz. Kayıtlar kronolojik sıralanır, tekrarlanan saatler
        elenir.
        """
        weather_by_time: dict[str, CurrentWeatherPoint] = {}
        for point in weather:
            weather_by_time.setdefault(point.time, point)
        joined: List[Tuple[AirPoint, CurrentWeatherPoint]] = []
        seen: set[str] = set()
        for point in sorted(points, key=lambda p: p.time):
            if point.time in seen:
                continue  # tekrarlanan saat
            seen.add(point.time)
            weather_point = weather_by_time.get(point.time)
            if weather_point is None:
                continue
            if (
                weather_point.temperature is None
                or weather_point.wind_direction is None
            ):
                continue
            if any(
                getattr(point, field) is None
                for field in REQUIRED_POLLUTANT_FIELDS
            ):
                continue
            joined.append((point, weather_point))
        return joined

    @staticmethod
    def _records_from_joined(
        joined: List[Tuple[AirPoint, CurrentWeatherPoint]]
    ) -> list[dict[str, Any]]:
        """Birleştirilmiş saat çiftlerini motor girişine dönüştürür.

        CO μg/m³ → ppm'e çevrilir (motor eşikleri ppm ölçeğinde). Rüzgâr
        hızı gerçek meteoroloji verisinden km/h → m/s dönüştürülerek
        taşınır; eksikse None'dır (uydurulmaz, motor doğrular).
        """
        records: list[dict[str, Any]] = []
        for point, weather_point in joined:
            local_time = datetime.fromisoformat(point.time)
            records.append(
                {
                    "hour": local_time.hour,
                    "is_weekend": local_time.weekday() >= 5,
                    "temp_c": weather_point.temperature,
                    "wind_from_deg": weather_point.wind_direction,
                    "wind_speed_ms": (
                        weather_point.wind_speed / 3.6
                        if weather_point.wind_speed is not None
                        else None
                    ),
                    "pm25": point.pm2_5,
                    "pm10": point.pm10,
                    "no2": point.no2,
                    "so2": point.so2,
                    "co": point.co * CO_UGM3_TO_PPM,
                }
            )
        return records

    @staticmethod
    def build_engine_records(
        points: List[AirPoint], weather: List[CurrentWeatherPoint]
    ) -> list[dict[str, Any]]:
        """Hava kalitesi + meteoroloji serisini motor girişine dönüştürür.

        Kayıt, yalnızca her iki kaynakta da aynı saat için eksiksiz veri
        varsa üretilir; eksik kirletici/metoroloji değeri 0 ile doldurulmaz.
        """
        return AirAnalysisService._records_from_joined(
            AirAnalysisService.join_series(points, weather)
        )

    async def _collect(self) -> AnalysisWindow:
        """Son 14 günün analiz penceresini paylaşılan cache üzerinden toplar.

        Diğer endpoint'lerle aynı önbellek girdilerini (tarih aralıklı
        anahtarlar) kullanır; böylece analiz, öncelikler ve rapor
        endpoint'leri dış veriyi tekrar tekrar çekmez. Geleceğe ait tahmin
        saatleri gözlem sayılmaz: yalnızca şu ana kadarki saatler
        birleştirmeye katılır. Veri yetersizliği ile API hatası ayrıdır:
        API hatası istisna olarak yükselir (502/504'e eşlenir), yetersiz
        veri ise 200 + insufficientData olarak döner.
        """
        now = datetime.now(timezone(timedelta(hours=3)))
        end_date = now.date()
        start_date = end_date - timedelta(days=ANALYSIS_WINDOW_DAYS - 1)
        air_result = await get_cached_air_history(
            self._air_service, start_date.isoformat(), end_date.isoformat()
        )
        weather_result = await get_cached_weather_history(
            self._weather_service, start_date.isoformat(), end_date.isoformat()
        )
        air = air_result.value
        # Gelecek saatler (bugünün tahmin dilimi) gözlem sayılmaz.
        air_points = [
            point
            for point in air.hourly
            if datetime.fromisoformat(point.time) <= now
        ]
        weather_points = [
            point
            for point in weather_result.value
            if datetime.fromisoformat(point.time) <= now
        ]
        joined = self.join_series(air_points, weather_points)
        return AnalysisWindow(
            air=air,
            air_points=air_points,
            weather_points=weather_points,
            joined=joined,
            records=self._records_from_joined(joined),
            used_fallback=(
                air_result.used_fallback or weather_result.used_fallback
            ),
        )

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
        self,
        points: List[AirPoint],
        weather: List[CurrentWeatherPoint],
        sample_hours: int,
    ) -> TemporalFeatures:
        """14 günlük pencereden zamansal özellikler üretir.

        Saatlik profil, sözleşmedeki gibi saat başına ORTALAMADIR (14
        günlük pencerede her saat ~14 örnek taşır). Hesaplanmayan
        korelasyonlar uydurulmaz (boş liste).
        """
        hourly_values: dict[str, List[List[float]]] = {
            field: [[] for _ in range(24)] for field in POLLUTANT_FIELDS
        }
        weekday_values: dict[str, List[float]] = {f: [] for f in POLLUTANT_FIELDS}
        weekend_values: dict[str, List[float]] = {f: [] for f in POLLUTANT_FIELDS}
        for point in points:
            local_time = datetime.fromisoformat(point.time)
            target = weekend_values if local_time.weekday() >= 5 else weekday_values
            for field in POLLUTANT_FIELDS:
                value = getattr(point, field)
                if value is None:
                    continue
                hourly_values[field][local_time.hour].append(value)
                target[field].append(value)
        hourly_profile: dict[str, List[Optional[float]]] = {
            field: [_mean(values) for values in hourly_values[field]]
            for field in POLLUTANT_FIELDS
        }
        wind_values = [
            point.wind_direction for point in weather
            if point.wind_direction is not None
        ]
        return TemporalFeatures(
            hourly_profile=hourly_profile,
            weekday_mean={f: _mean(v) for f, v in weekday_values.items() if v},
            weekend_mean={f: _mean(v) for f, v in weekend_values.items() if v},
            correlations=[],  # hesaplanmıyor; uydurma korelasyon üretilmez
            dominant_wind_direction=_circular_mean_degrees(wind_values),
            sample_hours=sample_hours,
        )

    # ── Ekran 2: Kaynak analizi ───────────────────────────────────

    async def get_source_analysis(self) -> Tuple[SourceAnalysisData, bool]:
        self._require_engine()
        window = await self._collect()
        records = window.records
        generated_at = _now_iso()
        quality = self._quality_with_stale_warning(window.air, window.used_fallback)

        # Sözleşme kuralı: 168 eksiksiz saatin altında sonuç çıkarılmaz.
        if len(records) < ANALYSIS_MIN_HOURS:
            return (
                SourceAnalysisData(
                    generated_at=generated_at,
                    disclaimer_tr=DISCLAIMER_TR,
                    insufficient_data=True,
                    hypotheses=self._insufficient_hypotheses(),
                    features=self._build_features(
                        window.air_points, window.weather_points, len(records)
                    ),
                    quality=quality,
                    provenance=self._provenance(),
                ),
                window.used_fallback,
            )

        try:
            patterns = karabuk_ai_engine.analyze_hourly_patterns(records)
            attribution = karabuk_ai_engine.compute_source_attribution(
                records, patterns
            )
        except Exception as exc:
            raise AnalysisEngineError("Kaynak analizi hesaplanamadı") from exc

        breakdown: dict[str, int] = attribution["breakdown"]
        confidence = CONFIDENCE_MAP.get(attribution["confidence"], "low")
        clues: list[str] = attribution["evidence"]

        hypotheses = []
        for tr_key, pct in breakdown.items():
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
        if window.used_fallback:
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
                features=self._build_features(
                    window.air_points, window.weather_points, len(records)
                ),
                quality=quality,
                provenance=self._provenance(),
            ),
            window.used_fallback,
        )

    # ── Ekran 3: Öncelikli müdahaleler ────────────────────────────

    async def get_priorities(self) -> Tuple[PriorityListData, bool]:
        self._require_engine()
        window = await self._collect()
        records = window.records
        generated_at = _now_iso()

        # Yetersiz veride müdahale önerisi sıralaması anlamlı değildir.
        if len(records) < ANALYSIS_MIN_HOURS:
            return (
                PriorityListData(
                    generated_at=generated_at,
                    actions=[],
                    insufficient_data=True,
                    provenance=self._provenance(),
                ),
                window.used_fallback,
            )

        try:
            patterns = karabuk_ai_engine.analyze_hourly_patterns(records)
            attribution = karabuk_ai_engine.compute_source_attribution(
                records, patterns
            )
            status_info = karabuk_ai_engine.determine_air_status(patterns)
            interventions, _sensitive_groups = (
                karabuk_ai_engine.build_interventions_and_groups(
                    status_info, attribution, patterns
                )
            )
        except Exception as exc:
            raise AnalysisEngineError("Müdahale önerileri hesaplanamadı") from exc

        breakdown: dict[str, int] = attribution["breakdown"]
        confidence_tr: str = attribution["confidence"]
        top_pct = max(breakdown.values())
        urgency = URGENCY_BY_STATUS.get(status_info["level"], 0.5)
        evidence_strength = min(1.0, top_pct / 100.0)

        actions: List[PriorityAction] = []
        for index, card in enumerate(interventions):
            source_id = SOURCE_NAME_TO_ID.get(card["kaynak"], "unknown")
            etiket = card["etiket"]
            horizon = "immediate" if etiket == "Hemen yapılabilir" else "long_term"
            benefit = _BENEFIT_BY_LABEL.get(etiket, 0.5)
            feasibility = 0.9 if horizon == "immediate" else 0.4
            # priorityScore doğrudan motorun öncelik puanından (0-100)
            # 0-1 aralığına ölçeklenir; motor sıralaması korunur.
            priority_score = round(
                min(1.0, max(0.0, card["oncelik_puani"] / 100.0)), 4
            )
            actions.append(
                PriorityAction(
                    id=f"action-{index + 1}",
                    title_tr=card["oneri"],
                    related_source=source_id,
                    horizon=horizon,
                    evidence_strength=round(evidence_strength, 4),
                    environmental_benefit_potential=benefit,
                    urgency=urgency,
                    feasibility=feasibility,
                    priority_score=priority_score,
                    rationale_tr=(
                        f"{SOURCE_LABELS_TR[source_id]} için deneysel kaynak "
                        f"hipotezi puanı {card['pay_yuzde']} "
                        f"(güven: {confidence_tr}; emisyon katkı payı değildir). "
                        f"Etiket: {etiket}; "
                        f"motor öncelik puanı: {card['oncelik_puani']:g}."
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
            window.used_fallback,
        )

    # ── Ekran 6: Belediye raporu ──────────────────────────────────

    async def get_report(self) -> Tuple[MunicipalReportData, bool]:
        self._require_engine()
        window = await self._collect()
        records = window.records
        generated_at = _now_iso()

        # Yetersiz veride rapor kesin sonuç yazmaz.
        if len(records) < ANALYSIS_MIN_HOURS:
            sections = [
                ReportSection(
                    id="current_status",
                    title_tr="Mevcut Durum",
                    body_tr=(
                        "Karabük için analiz penceresinde (son 14 gün) en az "
                        "168 eksiksiz saatlik veri bulunamadı "
                        f"(mevcut: {len(records)} saat); kesin değerlendirme "
                        "yapılmadı."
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
                window.used_fallback,
            )

        try:
            patterns = karabuk_ai_engine.analyze_hourly_patterns(records)
            attribution = karabuk_ai_engine.compute_source_attribution(
                records, patterns
            )
            status_info = karabuk_ai_engine.determine_air_status(patterns)
            interventions, _sensitive_groups = (
                karabuk_ai_engine.build_interventions_and_groups(
                    status_info, attribution, patterns
                )
            )
        except Exception as exc:
            raise AnalysisEngineError("Belediye raporu üretilemedi") from exc

        # Rapor üretimi ağ çağrısı (Gemini) içerebilir: FastAPI event
        # loop'unu bloke etmesin diye iş parçacığında ve açık bir zaman
        # aşımıyla çalıştırılır. Zaman aşımı, API hatası, boş veya geçersiz
        # yanıtta deterministik şablon rapora geçilir — rapor endpoint'i
        # bu yüzden hata vermez. API anahtarı yanıta/loga yazılmaz.
        try:
            report_text, report_generator = await asyncio.wait_for(
                asyncio.to_thread(
                    karabuk_ai_engine.generate_municipality_report_with_status,
                    city="Karabük",
                    status_info=status_info,
                    attribution=attribution,
                    patterns=patterns,
                    interventions=interventions,
                ),
                timeout=settings.gemini_timeout_seconds,
            )
        except Exception:
            report_text = karabuk_ai_engine.build_fallback_municipality_report(
                "Karabük", status_info, attribution, interventions
            )
            report_generator = "template"

        # Güncel değerler, penceredeki son EKSİKSİZ saatten alınır; veri
        # saati açıkça belirtilir (hesaplanmamış saat uydurulmaz).
        current = window.joined[-1][0]
        breakdown: dict[str, int] = attribution["breakdown"]
        # Deneysel hipotez puanları: % işareti ve "kaynaklı" kalıbı kullanılmaz
        # (emisyon katkı payı izlenimi vermemek için).
        distribution_text = ", ".join(
            f"{SOURCE_LABELS_TR[SOURCE_ID_MAP[key]]} {pct} puan"
            for key, pct in sorted(breakdown.items(), key=lambda x: x[1], reverse=True)
        )
        # Üretici etiketi GERÇEK kullanımı yansıtır: Gemini'den geçerli metin
        # alındıysa "gemini"; aksi every durumda (anahtar yok, hata, boş
        # yanıt, zaman aşımı) şablona düşüldüyse "template".
        report_is_gemini = report_generator == "gemini"

        sections = [
            ReportSection(
                id="current_status",
                title_tr="Mevcut Durum",
                body_tr=(
                    (f"Dikkat: Bu rapor önbellekteki eski veriyle üretildi; "
                     "güncel durumu yansıtmayabilir. " if window.used_fallback else "")
                    + f"Karabük'te hava kalitesi durumu: {status_info['level']}. "
                    f"Son eksiksiz veri saati ({current.time}) değerleri — "
                    f"PM2.5: {_fmt(current.pm2_5)} μg/m³, "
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
                    f"Deneysel kaynak hipotezi puanları (emisyon katkı payı "
                    f"değildir): {distribution_text}. "
                    f"Güven düzeyi: {attribution['confidence']}. Bu puanlar "
                    "bilimsel olarak doğrulanmış emisyon katkı payları değildir; "
                    "kesin kaynak tespiti için resmî ölçüm gerekir."
                ),
            ),
            ReportSection(
                id="evidence",
                title_tr="Kanıtlar",
                body_tr=" ".join(attribution["evidence"]),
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
                    f"- {card['oneri']} (kaynak: {card['kaynak']}, "
                    f"etiket: {card['etiket']}, motor puanı: {card['oncelik_puani']:g})"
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
                body_tr=(
                    # Gemini metnindeki sayılar/iddialar giriş verisiyle
                    # doğrulanmadığı için açıkça işaretlenir.
                    "Not: Bu bölüm yapay zekâ (Gemini) tarafından üretildi; "
                    "metindeki sayılar giriş verisiyle doğrulanmamıştır.\n\n"
                    if report_is_gemini else ""
                ) + report_text,
            ),
        ]

        # numbersVerified yalnızca gerçekleştirilen doğrulamayı anlatır:
        # şablon rapor deterministik olarak giriş verilerinden üretildiği
        # için sayıları doğrudur (True); Gemini metni doğrulanmadı (False).
        return (
            MunicipalReportData(
                generated_at=generated_at,
                sections=sections,
                generator=report_generator,
                numbers_verified=not report_is_gemini,
                disclaimer_tr=self._report_disclaimer_tr(),
            ),
            window.used_fallback,
        )

    @staticmethod
    def _quality_with_stale_warning(air: AirHistoryData, used_fallback: bool):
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
