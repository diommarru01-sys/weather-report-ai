"""Yaşam tarzı önerileri, dışarı çıkma saatleri ve simülasyon servisi.

Tüm başlangıç verileri mevcut cache/fallback sisteminden otomatik alınır;
kullanıcı değer girmez. Hava kalitesi sınıflandırması sözleşmedeki
canonical EAQI tablosuyla (Open-Meteo european_aqi ölçeği) yapılır;
keyfî kirletici eşikleri üretilmez. Simülasyon sonuçları her zaman
``origin: "simulation"`` olarak etiketlenir.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Tuple

from app.core.cache import (
    get_cached_air_current,
    get_cached_air_forecast,
    get_cached_region_air_current,
    get_cached_region_weather_current,
    get_cached_weather_current,
    get_cached_weather_forecast,
)
from app.services.districts import get_district
from app.models.common import Provenance
from app.models.lifestyle import (
    RATING_TR,
    Activity,
    HourWeatherCompact,
    LifestyleCurrentData,
    OutdoorHourPoint,
    OutdoorHoursData,
    OutdoorRating,
    SimulationRequest,
    SimulationResultData,
)
from app.models.weather import CurrentWeatherPoint
from app.services.open_meteo import OpenMeteoAirQualityService
from app.services.weather import OpenMeteoWeatherService

# Canonical EAQI kategorileri — src/lib/contracts.ts içindeki
# EAQI_CATEGORIES tablosuyla birebir (ID'ler, eşikler ve Türkçe etiketler;
# Open-Meteo european_aqi ölçeği).
EAQI_CATEGORIES: list[tuple[str, str, float, Optional[float]]] = [
    ("good", "İyi", 0.0, 20.0),
    ("fair", "Makul", 20.0, 40.0),
    ("moderate", "Orta", 40.0, 60.0),
    ("poor", "Kötü", 60.0, 80.0),
    ("very_poor", "Çok kötü", 80.0, 100.0),
    ("extremely_poor", "Aşırı kötü", 100.0, None),
]

# Aktiviteye göre EAQI kategorisi → değerlendirme eşleşmesi. Efor
# arttıkça (koşu/bisiklet) aynı kategori daha katı değerlendirilir.
_ACTIVITY_RATINGS: dict[str, dict[str, OutdoorRating]] = {
    "default": {
        "good": "suitable", "fair": "suitable", "moderate": "caution",
        "poor": "unsuitable", "very_poor": "unsuitable", "extremely_poor": "unsuitable",
    },
    "walking": {
        "good": "suitable", "fair": "suitable", "moderate": "caution",
        "poor": "unsuitable", "very_poor": "unsuitable", "extremely_poor": "unsuitable",
    },
    "running": {
        "good": "suitable", "fair": "caution", "moderate": "unsuitable",
        "poor": "unsuitable", "very_poor": "unsuitable", "extremely_poor": "unsuitable",
    },
    "cycling": {
        "good": "suitable", "fair": "caution", "moderate": "unsuitable",
        "poor": "unsuitable", "very_poor": "unsuitable", "extremely_poor": "unsuitable",
    },
}

# EEA (Avrupa Çevre Ajansı) hava kalitesi endeksi genel nüfus önerilerinden
# derlenmiştir (kaynak: airindex.eea.europa.eu). Backend, /api/health-guidance
# ile aynı metin ailesini kullanır; çelişki olmaması için buradaki metinler
# EEA'nın GENEL nüfus için yayımladığı önerilerin Türkçe çevirisidir ve
# hassas nüfus notu EEA'nın hassas nüfus önerisinden eklenmiştir.
_OUTDOOR_WARNINGS = {
    "good": "Hava kalitesi iyi. Her zamanki açık hava etkinliklerinizin "
    "keyfini çıkarın.",
    "fair": "Hava kalitesi makul. Her zamanki açık hava etkinliklerinizin "
    "keyfini çıkarın.",
    "moderate": "Hava kalitesi orta. Her zamanki açık hava etkinliklerinize "
    "devam edebilirsiniz; hassas kişiler belirti yaşıyorsa açık havadaki "
    "yoğun etkinlikleri azaltmayı düşünebilir.",
    "poor": "Hava kalitesi kötü. Gözlerde yanma, öksürük veya boğaz ağrısı "
    "gibi belirtiler yaşıyorsanız açık havadaki yoğun etkinlikleri "
    "azaltmayı düşünün.",
    "very_poor": "Hava kalitesi çok kötü. Gözlerde yanma, öksürük veya boğaz "
    "ağrısı gibi belirtiler yaşıyorsanız açık havadaki yoğun etkinlikleri "
    "azaltmayı düşünün.",
    "extremely_poor": "Hava kalitesi aşırı kötü. Açık havada fiziksel "
    "aktiviteleri azaltın.",
}

_POLLUTION_SCENARIO_NOTE = (
    "Mevcut AI analiz motoru (karabuk_ai_engine) koşul değişikliklerine göre "
    "kirlilik projeksiyonu desteklememektedir; bu aşamada kirlilik senaryosu "
    "hesaplanmadı ve keyfî katsayılarla tahmin üretilmedi."
)

_RANK = {"suitable": 0, "caution": 1, "unsuitable": 2}


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=3))).isoformat(timespec="seconds")


def eaqi_category(value: float) -> Optional[Tuple[str, str]]:
    """EAQI değerini canonical kategoriye eşler; aralık dışında None."""
    for category_id, label, low, high in EAQI_CATEGORIES:
        if value >= low and (high is None or value < high):
            return category_id, label
    return None


def _worst(first: OutdoorRating, second: OutdoorRating) -> OutdoorRating:
    return first if _RANK[first] >= _RANK[second] else second


def _rating_from_category(activity: Activity, category_id: str) -> OutdoorRating:
    return _ACTIVITY_RATINGS[activity][category_id]


def clothing_advice(
    temperature: Optional[float],
    apparent_temperature: Optional[float],
    wind_speed: Optional[float],
    precipitation: Optional[float],
) -> list[str]:
    """Sıcaklık/hissedilen sıcaklık, rüzgâr ve yağışa göre kıyafet önerisi.

    Belirtilen eşikler giyinme önerisi sezgüleridir; hava kalitesi
    sınıflandırmasıyla karıştırılmaz. Veri eksikse öneri verilmez.
    """
    feel = apparent_temperature if apparent_temperature is not None else temperature
    advice: list[str] = []
    if feel is not None:
        if feel < -10:
            advice.append("Kalın mont, atkı, eldiven ve bere önerilir.")
        elif feel < 0:
            advice.append("Kalın mont ve atkı önerilir.")
        elif feel < 10:
            advice.append("Mont veya kalın ceket önerilir.")
        elif feel < 18:
            advice.append("Uzun kollu kıyafet veya ince mont önerilir.")
        elif feel <= 25:
            advice.append("Hafif kıyafet yeterli.")
        else:
            advice.append("Serin ve hafif kıyafet tercih edin; su bulundurun.")
    if precipitation is not None and precipitation > 0.2:
        advice.append("Şemsiye veya yağmurluk almanız önerilir.")
    if wind_speed is not None and wind_speed >= 25:
        advice.append("Rüzgâra koruyucu bir dış katman düşünün.")
    return advice


def _weather_downgrade(weather: Any) -> Tuple[OutdoorRating, list[str]]:
    """Meteoroloji koşullarına göre değerlendirmeyi düşürür ve gerekçe üretir."""
    rating: OutdoorRating = "suitable"
    reasons: list[str] = []
    if weather.precipitation is not None:
        if weather.precipitation > 1.0:
            rating = _worst(rating, "unsuitable")
            reasons.append(f"Yağış bekleniyor ({weather.precipitation:g} mm).")
        elif weather.precipitation > 0.2:
            rating = _worst(rating, "caution")
            reasons.append(f"Hafif yağış olabilir ({weather.precipitation:g} mm).")
    if weather.wind_speed is not None and weather.wind_speed >= 40:
        rating = _worst(rating, "caution")
        reasons.append(f"Kuvvetli rüzgâr ({weather.wind_speed:g} km/h).")
    if weather.temperature is not None:
        if weather.temperature <= -10:
            rating = _worst(rating, "caution")
            reasons.append(f"Dondurucu soğuk ({weather.temperature:g} °C).")
        elif weather.temperature >= 32:
            rating = _worst(rating, "caution")
            reasons.append(f"Yüksek sıcaklık ({weather.temperature:g} °C).")
    return rating, reasons


def _weather_provenance(note: str) -> Provenance:
    return Provenance(
        origin="model",
        source="Open-Meteo Forecast API",
        fetched_at=_now_iso(),
        note=note,
    )


class LifestyleService:
    """Cache'lenmiş verilerden yaşam tarzı önerileri üretir."""

    def __init__(
        self,
        air_service: OpenMeteoAirQualityService,
        weather_service: OpenMeteoWeatherService,
    ) -> None:
        self._air_service = air_service
        self._weather_service = weather_service

    # ── GET /api/lifestyle/current ────────────────────────────────

    async def get_current(self) -> Tuple[LifestyleCurrentData, bool]:
        air_result = await get_cached_air_current(self._air_service)
        weather_result = await get_cached_weather_current(self._weather_service)
        air = air_result.value
        weather = weather_result.value
        used_fallback = air_result.used_fallback or weather_result.used_fallback

        category = (
            eaqi_category(air.current.eaqi)
            if air.current.eaqi is not None
            else None
        )
        clothing = clothing_advice(
            weather.current.temperature,
            weather.current.apparent_temperature,
            weather.current.wind_speed,
            weather.current.precipitation,
        )
        notes: list[str] = []
        if not clothing:
            notes.append(
                "Sıcaklık/hissedilen sıcaklık verisi eksik; kıyafet önerisi yapılmadı."
            )
        if category is None:
            notes.append("EAQI verisi eksik; hava kalitesi uyarısı yapılamadı.")
        if used_fallback:
            notes.append(
                "Veriler önbellekteki eski başarılı kayıttan geçici olarak sunuluyor."
            )

        return (
            LifestyleCurrentData(
                generated_at=_now_iso(),
                location=air.location,
                weather=weather.current,
                air_quality=air.current,
                eaqi_category_id=category[0] if category else None,
                eaqi_category_label_tr=category[1] if category else None,
                clothing_tr=clothing,
                outdoor_warning_tr=(
                    _OUTDOOR_WARNINGS[category[0]]
                    if category
                    else "Hava kalitesi verisi şu anda yetersiz; dış ortam "
                    "değerlendirmesi yapılamadı."
                ),
                notes_tr=notes,
                provenance=list(air.provenance) + list(weather.provenance),
            ),
            used_fallback,
        )

    # ── GET /api/lifestyle/outdoor-hours ──────────────────────────

    async def get_outdoor_hours(
        self, activity: Activity = "default"
    ) -> Tuple[OutdoorHoursData, bool]:
        air_result = await get_cached_air_forecast(self._air_service)
        weather_result = await get_cached_weather_forecast(self._weather_service)
        air_forecast = air_result.value
        used_fallback = air_result.used_fallback or weather_result.used_fallback

        weather_by_time = {point.time: point for point in weather_result.value}
        hours: list[OutdoorHourPoint] = []
        for point in air_forecast.hourly:
            weather_point = weather_by_time.get(point.time)
            compact = HourWeatherCompact(
                temperature=weather_point.temperature if weather_point else None,
                apparent_temperature=(
                    weather_point.apparent_temperature if weather_point else None
                ),
                wind_speed=weather_point.wind_speed if weather_point else None,
                wind_direction=(
                    weather_point.wind_direction if weather_point else None
                ),
                precipitation=weather_point.precipitation if weather_point else None,
            )
            if point.eaqi is None:
                rating: OutdoorRating = "insufficient_data"
                reasons = ["Bu saat için hava kalitesi tahmini (EAQI) yok."]
                category = None
            else:
                category = eaqi_category(point.eaqi)
                rating = _rating_from_category(activity, category[0])
                reasons = [f"EAQI {point.eaqi:g} — {category[1]}."]
            if weather_point is not None:
                weather_rating, weather_reasons = _weather_downgrade(weather_point)
                if point.eaqi is not None:
                    rating = _worst(rating, weather_rating)
                reasons.extend(weather_reasons)
            hours.append(
                OutdoorHourPoint(
                    time=point.time,
                    eaqi=point.eaqi,
                    category_id=category[0] if category else None,
                    category_label_tr=category[1] if category else None,
                    rating=rating,
                    rating_tr=RATING_TR[rating],
                    reasons_tr=reasons,
                    weather=compact,
                )
            )

        suitable = [hour.time for hour in hours if hour.rating == "suitable"]
        unsuitable = [hour.time for hour in hours if hour.rating == "unsuitable"]
        has_suitable = bool(suitable)
        none_note: Optional[str] = None
        if not has_suitable:
            if hours and all(hour.rating == "insufficient_data" for hour in hours):
                none_note = (
                    "Hava kalitesi tahmin verisi yetersiz; değerlendirme yapılamadı."
                )
            else:
                none_note = (
                    "Önümüzdeki dönemde dışarı çıkma için uygun saat bulunamadı."
                )

        return (
            OutdoorHoursData(
                generated_at=_now_iso(),
                activity=activity,
                hours=hours,
                suitable_hours=suitable,
                unsuitable_hours=unsuitable,
                has_suitable_hour=has_suitable,
                none_suitable_note_tr=none_note,
                provenance=list(air_forecast.provenance)
                + [_weather_provenance("Saatlik meteoroloji tahmini; model verisidir.")],
            ),
            used_fallback,
        )

    # ── POST /api/simulation ──────────────────────────────────────

    async def run_simulation(
        self, request: SimulationRequest
    ) -> Tuple[SimulationResultData, bool]:
        # Geriye dönük uyumlu ilçe seçimi: districtId verilirse seçili ilçenin
        # canlı başlangıç verileri kullanılır (regions compare ile aynı
        # cache anahtarları → aynı veri tek dış istekle paylaşılır);
        # verilmezse mevcut Karabük Merkez davranışı sürer.
        if request.district_id is not None:
            district = get_district(request.district_id)
            # Literal tip bilinmeyen kimliği zaten 422'ye düşürür.
            if district is not None:
                air_service = self._air_service.for_location(
                    district["lat"], district["lon"], district["name"]
                )
                weather_service = self._weather_service.for_location(
                    district["lat"], district["lon"], district["name"]
                )
                air_result = await get_cached_region_air_current(
                    air_service, district["id"]
                )
                weather_result = await get_cached_region_weather_current(
                    weather_service, district["id"]
                )
            else:  # pragma: no cover — Literal tip koruması
                air_result = await get_cached_air_current(self._air_service)
                weather_result = await get_cached_weather_current(
                    self._weather_service
                )
        else:
            air_result = await get_cached_air_current(self._air_service)
            weather_result = await get_cached_weather_current(
                self._weather_service
            )
        air = air_result.value
        base_weather: CurrentWeatherPoint = weather_result.value.current
        used_fallback = air_result.used_fallback or weather_result.used_fallback

        effective = HourWeatherCompact(
            temperature=(
                request.temperature
                if request.temperature is not None
                else base_weather.temperature
            ),
            # Kullanıcı sıcaklığı değiştirdiyse hissedilen değer geçersizdir.
            apparent_temperature=(
                None if request.temperature is not None
                else base_weather.apparent_temperature
            ),
            wind_speed=(
                request.wind_speed
                if request.wind_speed is not None
                else base_weather.wind_speed
            ),
            wind_direction=base_weather.wind_direction,
            precipitation=(
                request.precipitation
                if request.precipitation is not None
                else base_weather.precipitation
            ),
        )
        clothing = clothing_advice(
            effective.temperature,
            effective.apparent_temperature,
            effective.wind_speed,
            effective.precipitation,
        )

        if air.current.eaqi is None:
            rating: OutdoorRating = "insufficient_data"
            reasons = ["EAQI verisi yok; kirlilik değerlendirmesi yapılamadı."]
        else:
            category = eaqi_category(air.current.eaqi)
            rating = _rating_from_category("default", category[0])
            reasons = [
                f"EAQI {air.current.eaqi:g} — {category[1]} "
                "(mevcut model verisi; simülasyonda değiştirilmedi)."
            ]
        weather_rating, weather_reasons = _weather_downgrade(effective)
        if air.current.eaqi is not None:
            rating = _worst(rating, weather_rating)
        reasons.extend(weather_reasons)

        factor_notes = []
        if request.traffic_factor is not None:
            factor_notes.append(f"trafik katsayısı {request.traffic_factor:g}")
        if request.industry_factor is not None:
            factor_notes.append(f"sanayi katsayısı {request.industry_factor:g}")
        pollution_note = _POLLUTION_SCENARIO_NOTE
        if factor_notes:
            pollution_note += (
                " Kullanıcı tarafından verilen " + " ve ".join(factor_notes)
                + " kaydedildi; ancak kirlilik tahmini üretilmedi."
            )

        return (
            SimulationResultData(
                generated_at=_now_iso(),
                base_data_time=air.current.time,
                base_data_note_tr=(
                    "Temel veriler otomatik olarak Open-Meteo model verisinden "
                    f"alındı (veri saati: {air.current.time})."
                ),
                effective_weather=effective,
                clothing_tr=clothing,
                outdoor_rating=rating,
                outdoor_rating_tr=RATING_TR[rating],
                outdoor_reasons_tr=reasons,
                pollution_scenario=None,
                pollution_scenario_note_tr=pollution_note,
                provenance=[
                    Provenance(
                        origin="simulation",
                        source="Weather-Report-Ai simülasyon",
                        fetched_at=_now_iso(),
                        note="Sonuçlar simülasyondur; gerçek ölçüm veya tahmin "
                        "değildir. Temel veri Open-Meteo model verisidir.",
                    )
                ],
            ),
            used_fallback,
        )
