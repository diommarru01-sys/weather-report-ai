from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import Any

# İsteğe bağlı Gemini API SDK desteği (yüklü değilse veya anahtar yoksa fallback devreye girer)
try:
    from google import genai  # type: ignore

    HAS_GENAI_SDK = True
except Exception:
    genai = None
    HAS_GENAI_SDK = False


# ==============================================================================
# 1. VERİ YAPILARI VE YARDIMCI FONKSİYONLAR
# ==============================================================================
@dataclass
class SourceScore:
    trafik: float = 0.0
    isinma: float = 0.0
    sanayi: float = 0.0
    atik: float = 0.0
    belirsiz: float = 0.0


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


# Motor kurallarının çalışması için zorunlu alanlar. Eksik alan VARSA VARSAYIL
# ÜRETİLMEZ; ValueError yükseltilir (backend adaptörü eksiksiz kayıtları zaten
# garanti eder; motor doğrudan kullanılırsa eksik veri sessizce uydurma
# değerlere dönüşmez).
_REQUIRED_RECORD_FIELDS = (
    "hour",
    "is_weekend",
    "temp_c",
    "wind_from_deg",
    "pm25",
    "pm10",
    "no2",
    "so2",
    "co",
)


def normalize_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Kaydı motor içi biçime dönüştürür ve doğrular.

    - Eksik zorunlu alan → ValueError (varsayıl sayı üretilmez).
    - NaN / sonsuz değer → ValueError.
    - Negatif kirletici veya negatif rüzgâr hızı → ValueError.
    - ``wind_speed`` kurallarda kullanılmadığından isteğe bağlıdır;
      verilmişse doğrulanır, verilmemişse None taşınır (uydurulmaz).
    """
    missing = [
        field for field in _REQUIRED_RECORD_FIELDS if rec.get(field) is None
    ]
    if missing:
        raise ValueError(
            f"Kayıtta eksik zorunlu alan(lar): {', '.join(missing)}"
        )

    def _finite(value: Any, name: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"Alan değeri NaN/sonsuz: {name}")
        return number

    hour = int(rec["hour"])
    if not 0 <= hour <= 23:
        raise ValueError(f"Saat değeri aralık dışında: {hour}")
    temp_c = _finite(rec["temp_c"], "temp_c")
    wind_from_deg = _finite(rec["wind_from_deg"], "wind_from_deg")
    pollutants = {
        name: _finite(rec[name], name)
        for name in ("pm25", "pm10", "no2", "so2", "co")
    }
    for name, value in pollutants.items():
        if value < 0:
            raise ValueError(f"Negatif kirletici değeri: {name}={value}")

    wind_speed_raw = rec.get("wind_speed_ms", rec.get("wind_speed"))
    wind_speed: float | None = None
    if wind_speed_raw is not None:
        wind_speed = _finite(wind_speed_raw, "wind_speed")
        if wind_speed < 0:
            raise ValueError(f"Negatif rüzgâr hızı: {wind_speed}")

    return {
        "hour": hour % 24,
        "is_weekend": bool(rec["is_weekend"]),
        "temp_c": temp_c,
        "wind_from_deg": wind_from_deg % 360.0,
        "wind_speed": wind_speed,
        **pollutants,
    }


def is_wind_in_sector(deg: float, start_deg: float, end_deg: float) -> bool:
    """0-360 derece aralığında rüzgar yönünün belirli sektörde olup olmadığını kontrol eder."""
    d = deg % 360.0
    s = start_deg % 360.0
    e = end_deg % 360.0
    if s <= e:
        return s <= d <= e
    return d >= s or d <= e


# ==============================================================================
# 2. SAATLİK ÖRÜNTÜ ANALİZİ (MADDE 2) & HİPOTEZ PUANLAMA (MADDE 1 & 3)
# ==============================================================================
def analyze_hourly_patterns(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Saatlik serideki zaman, sıcaklık, rüzgar ve kirletici örüntülerini çıkarır."""
    norm = [normalize_record(r) for r in records]
    if not norm:
        return {
            "count": 0,
            "avg_pm25": 0.0,
            "avg_pm10": 0.0,
            "avg_no2": 0.0,
            "avg_so2": 0.0,
            "avg_co": 0.0,
            "avg_temp_c": 12.0,
            "pm25_trend": "stabil",
            "rush_hour_count": 0,
            "evening_cold_count": 0,
            "industrial_wind_count": 0,
            "hours": [],
        }

    count = len(norm)
    avg_pm25 = sum(r["pm25"] for r in norm) / count
    avg_pm10 = sum(r["pm10"] for r in norm) / count
    avg_no2 = sum(r["no2"] for r in norm) / count
    avg_so2 = sum(r["so2"] for r in norm) / count
    avg_co = sum(r["co"] for r in norm) / count
    avg_temp_c = sum(r["temp_c"] for r in norm) / count

    if count >= 2:
        delta_pm25 = norm[-1]["pm25"] - norm[0]["pm25"]
        if delta_pm25 >= 6.0:
            pm25_trend = "yukselis"
        elif delta_pm25 <= -6.0:
            pm25_trend = "dusus"
        else:
            pm25_trend = "stabil"
    else:
        pm25_trend = "tek_saat"

    rush_hour_count = sum(
        1 for r in norm if (7 <= r["hour"] <= 10 or 17 <= r["hour"] <= 20)
    )
    evening_cold_count = sum(
        1 for r in norm if (r["hour"] >= 18 or r["hour"] <= 6) and r["temp_c"] <= 10.0
    )
    # Karabük vadisi/sanayi koridoru için güney-güneybatı / batı yönlü rüzgar örneği (165° - 255°)
    industrial_wind_count = sum(
        1 for r in norm if is_wind_in_sector(r["wind_from_deg"], 165.0, 255.0)
    )

    return {
        "count": count,
        "avg_pm25": round(avg_pm25, 1),
        "avg_pm10": round(avg_pm10, 1),
        "avg_no2": round(avg_no2, 1),
        "avg_so2": round(avg_so2, 1),
        "avg_co": round(avg_co, 2),
        "avg_temp_c": round(avg_temp_c, 1),
        "pm25_trend": pm25_trend,
        "rush_hour_count": rush_hour_count,
        "evening_cold_count": evening_cold_count,
        "industrial_wind_count": industrial_wind_count,
        "hours": [r["hour"] for r in norm],
    }


def compute_source_attribution(
    records: list[dict[str, Any]], patterns: dict[str, Any]
) -> dict[str, Any]:
    """
    Trafik, Isınma, Sanayi ve Atık hipotezlerine göre saatlik verileri puanlar,
    yüzdelik dağılımı çıkarır, güven düzeyi ve gerekçeler üretir (Madde 1, 3, 4).
    """
    norm = [normalize_record(r) for r in records]
    totals = SourceScore()
    evidence: list[str] = []
    signal_strength = 0.0

    for r in norm:
        h = r["hour"]
        weekend = r["is_weekend"]
        temp = r["temp_c"]
        wind_deg = r["wind_from_deg"]
        pm25 = r["pm25"]
        pm10 = r["pm10"]
        no2 = r["no2"]
        so2 = r["so2"]
        co = r["co"]

        # --- HİPOTEZ 1: TRAFİK ---
        trafik_pts = 0.0
        is_rush = (7 <= h <= 10) or (17 <= h <= 20)
        if is_rush and not weekend:
            trafik_pts += 22.0
            signal_strength += 1.0
        elif is_rush and weekend:
            trafik_pts += 11.0
            signal_strength += 0.5
        if no2 >= 35.0 or co >= 1.1:
            trafik_pts += 20.0
            signal_strength += 1.0
        if pm25 >= 25.0 and is_rush:
            trafik_pts += 12.0
            signal_strength += 0.6

        # --- HİPOTEZ 2: ISINMA ---
        isinma_pts = 0.0
        is_heating_hour = (h >= 18) or (h <= 8)
        if temp <= 5.0:
            isinma_pts += 26.0
            signal_strength += 1.1
        elif temp <= 11.0:
            isinma_pts += 14.0
            signal_strength += 0.6
        if is_heating_hour and temp <= 12.0:
            isinma_pts += 14.0
            signal_strength += 0.6
        if pm25 >= 35.0 and temp <= 10.0:
            isinma_pts += 14.0
            signal_strength += 0.7

        # --- HİPOTEZ 3: SANAYİ ---
        sanayi_pts = 0.0
        in_ind_sector = is_wind_in_sector(wind_deg, 165.0, 255.0)
        if in_ind_sector:
            sanayi_pts += 24.0
            signal_strength += 1.0
        if so2 >= 20.0 or pm10 >= 65.0:
            sanayi_pts += 22.0
            signal_strength += 1.0
        if in_ind_sector and (pm25 >= 30.0 or so2 >= 18.0):
            sanayi_pts += 14.0
            signal_strength += 0.7

        # --- HİPOTEZ 4: ATIK / LOKAL ANOMALİ ---
        atik_pts = 0.0
        pm_ratio = pm25 / max(pm10, 1.0)
        unexplained_spike = (
            pm25 >= 45.0
            and no2 < 35.0
            and so2 < 20.0
            and temp > 10.0
            and not is_rush
        )
        if unexplained_spike:
            atik_pts += 25.0
            signal_strength += 0.8
        elif pm_ratio > 0.78 and pm25 >= 35.0 and not is_rush and temp > 12.0:
            atik_pts += 12.0
            signal_strength += 0.4

        # Sinyaller zayıfsa belirsizlik payı ekle
        raw_sum = trafik_pts + isinma_pts + sanayi_pts + atik_pts
        belirsiz_pts = max(0.0, 28.0 - raw_sum * 0.45)

        totals.trafik += trafik_pts
        totals.isinma += isinma_pts
        totals.sanayi += sanayi_pts
        totals.atik += atik_pts
        totals.belirsiz += belirsiz_pts

    grand_total = (
        totals.trafik
        + totals.isinma
        + totals.sanayi
        + totals.atik
        + totals.belirsiz
    )
    if grand_total <= 0:
        breakdown = {
            "trafik": 0,
            "isinma": 0,
            "sanayi": 0,
            "atik": 0,
            "belirsiz": 100,
        }
    else:
        raw_pct = {
            "trafik": (totals.trafik / grand_total) * 100.0,
            "isinma": (totals.isinma / grand_total) * 100.0,
            "sanayi": (totals.sanayi / grand_total) * 100.0,
            "atik": (totals.atik / grand_total) * 100.0,
            "belirsiz": (totals.belirsiz / grand_total) * 100.0,
        }
        # Toplamı tam 100 yapacak şekilde yuvarla
        breakdown = {k: int(round(v)) for k, v in raw_pct.items()}
        diff = 100 - sum(breakdown.values())
        if diff != 0:
            dominant_key = max(breakdown, key=lambda k: breakdown[k])
            breakdown[dominant_key] = max(0, breakdown[dominant_key] + diff)

    # Gerekçeler (Madde 4)
    if patterns["rush_hour_count"] > 0 and patterns["avg_no2"] >= 30.0:
        evidence.append(
            f"İpucu: Yoğun trafik saatlerine denk gelen {patterns['rush_hour_count']} "
            f"kayıtta NO2 ortalaması {patterns['avg_no2']} µg/m³ seviyesinde."
        )
    if patterns["evening_cold_count"] > 0 and patterns["avg_temp_c"] <= 10.0:
        evidence.append(
            f"İpucu: Düşük sıcaklık ({patterns['avg_temp_c']}°C) ve akşam/gece saatlerinde konut ısınma etkisi öne çıkıyor."
        )
    if patterns["industrial_wind_count"] > 0:
        evidence.append(
            f"İpucu: Rüzgar yönü ({patterns['industrial_wind_count']}/{patterns['count']} kayıtta) sanayi/vadi koridoruyla uyumlu."
        )
    if breakdown["atik"] >= 15:
        evidence.append(
            "İpucu: Klasik trafik/ısınma kalıbı dışında kalan ince partikül artışı lokal/atık yakma hipotezini destekliyor."
        )
    if not evidence:
        evidence.append(
            "İpucu: Saatlik model verisi sinyalleri orta şiddette; tek bir kaynağa keskin ayrışma sınırlı."
        )

    # Güven düzeyi (Madde 4)
    clarity_score = signal_strength * 14.0 - (breakdown["belirsiz"] * 0.55)
    if clarity_score >= 24.0 and breakdown["belirsiz"] <= 35:
        confidence = "Yüksek"
    elif clarity_score >= 10.0 and breakdown["belirsiz"] <= 55:
        confidence = "Orta"
    else:
        confidence = "Düşük"

    dominant_source = max(
        ["trafik", "isinma", "sanayi", "atik"], key=lambda k: breakdown[k]
    )

    return {
        "breakdown": breakdown,
        "dominant_source": dominant_source,
        "confidence": confidence,
        "evidence": evidence[:3],
    }


# ==============================================================================
# 3. HAVA DURUMU SEVİYESİ, MÜDAHALE ÖNCELİKLENDİRME VE HASSAS GRUPLAR (MADDE 5)
# ==============================================================================
def determine_air_status(patterns: dict[str, Any]) -> dict[str, Any]:
    pm25 = patterns["avg_pm25"]
    pm10 = patterns["avg_pm10"]

    if pm25 >= 55.0 or pm10 >= 120.0:
        return {
            "level": "Yüksek Risk",
            "color_code": "red",
            "summary": "Hava kalitesi kritik seviyede; acil önlem ve hassas grup koruması gerekli.",
        }
    if pm25 >= 25.0 or pm10 >= 60.0:
        return {
            "level": "Dikkat",
            "color_code": "amber",
            "summary": "Kirletici seviyeleri eşik üzerinde; kaynak odaklı müdahale öneriliyor.",
        }
    return {
        "level": "İyi",
        "color_code": "green",
        "summary": "Hava kalitesi genel olarak kabul edilebilir aralıkta seyrediyor.",
    }


def build_interventions_and_groups(
    status_info: dict[str, Any],
    attribution: dict[str, Any],
    patterns: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    breakdown = attribution["breakdown"]
    interventions: list[dict[str, Any]] = []

    ranked_sources = sorted(
        [
            ("sanayi", breakdown["sanayi"]),
            ("trafik", breakdown["trafik"]),
            ("isinma", breakdown["isinma"]),
            ("atik", breakdown["atik"]),
        ],
        key=lambda x: x[1],
        reverse=True,
    )

    for src, pct in ranked_sources:
        if pct < 15:
            continue
        if src == "sanayi":
            interventions.append(
                {
                    "kaynak": "Sanayi",
                    "pay_yuzde": pct,
                    "oneri": "Rüzgar yerleşim yerine döndüğünde baca gazı emisyon ve filtre kayıtlarını denetle.",
                    "etiket": "Hemen yapılabilir",
                    "oncelik_puani": pct + 15,
                }
            )
        elif src == "trafik":
            interventions.append(
                {
                    "kaynak": "Trafik",
                    "pay_yuzde": pct,
                    "oneri": "Yoğun saatlerde ana arterlerde sinyalizasyon akışını düzenle ve toplu taşımayı teşvik et.",
                    "etiket": "Hemen yapılabilir",
                    "oncelik_puani": pct + 10,
                }
            )
        elif src == "isinma":
            interventions.append(
                {
                    "kaynak": "Isınma",
                    "pay_yuzde": pct,
                    "oneri": "Akşam saatlerinde düşük kaliteli yakıt kullanım denetimini artır ve soba/kazan bilgilendirmesi yap.",
                    "etiket": "Kısa vadeli",
                    "oncelik_puani": pct + 8,
                }
            )
        elif src == "atik":
            interventions.append(
                {
                    "kaynak": "Atık",
                    "pay_yuzde": pct,
                    "oneri": "Açıkta atık yakma ihbarlarını hızlandır ve zabıta/çevre devriyelerini ilgili bölgeye yönlendir.",
                    "etiket": "Hemen yapılabilir",
                    "oncelik_puani": pct + 12,
                }
            )

    if breakdown["belirsiz"] >= 40:
        interventions.append(
            {
                "kaynak": "Sensör / Veri",
                "pay_yuzde": breakdown["belirsiz"],
                "oneri": "Kritik saatlerde istasyon sensör kalibrasyonunu ve meteoroloji/kirletici veri akışını kontrol et.",
                "etiket": "Hemen yapılabilir",
                "oncelik_puani": 50,
            }
        )

    if not interventions:
        interventions.append(
            {
                "kaynak": "Genel İzleme",
                "pay_yuzde": 0,
                "oneri": "Saatlik istasyon verilerini rutin periyotlarla izlemeye devam et.",
                "etiket": "Rutin",
                "oncelik_puani": 10,
            }
        )

    interventions.sort(key=lambda item: item["oncelik_puani"], reverse=True)

    # Hassas gruplar (Ekran 4)
    high_risk = status_info["level"] == "Yüksek Risk"
    attention = status_info["level"] == "Dikkat"
    default_priority = "Yüksek" if (high_risk or attention) else "Orta"

    sensitive_groups = [
        {
            "grup": "Astım ve KOAH / Kalp Hastaları",
            "uyari": (
                "İlaç/reçete tedbirleri hazır tutulmalı; açık alanda efordan kaçınılmalı ve semptomda sağlık birimine başvurulmalı."
                if (high_risk or attention)
                else "Güncel ölçümler takip edilmeli, hassasiyet durumunda kısa süreli açık hava yürüyüşleri tercih edilmeli."
            ),
            "oncelik": "Yüksek" if (high_risk or patterns["avg_pm25"] >= 35) else default_priority,
        },
        {
            "grup": "Çocuklar ve Okul Çağındaki Öğrenciler",
            "uyari": (
                "Teneffüs ve açık hava spor etkinlikleri iç mekâna alınmalı veya yoğun saatler dışında planlanmalı."
                if (high_risk or attention)
                else "Normal okul akışı sürdürülebilir; rüzgarlı ve tozlu saatlerde gözlem yapılmalı."
            ),
            "oncelik": default_priority,
        },
        {
            "grup": "65+ Yaşlılar ve Hamileler",
            "uyari": (
                "Yoğun trafik, ısınma veya sanayi rüzgarı saatlerinde pencereler kapalı tutulmalı ve zorunlu olmadıkça dışarı çıkılmamalı."
                if (high_risk or attention)
                else "Dış ortam planlarında gün ortası saatleri tercih edilebilir."
            ),
            "oncelik": default_priority,
        },
    ]

    return interventions, sensitive_groups


# ==============================================================================
# 4. GEMİNİ API ENTEGRASYONU VE BELEDİYE RAPORU (MADDE 6 & 7)
# ==============================================================================
# Kaynak anahtarları -> doğal Türkçe adlar (hipotez adları; emisyon kaynağı
# tespiti değildir).
_HYPOTHESIS_LABELS_TR = {
    "trafik": "trafik",
    "isinma": "ısınma",
    "sanayi": "sanayi",
    "atik": "atık",
    "belirsiz": "belirsiz kaynaklar",
}


def _hypotheses_text_tr(breakdown: dict[str, int]) -> str:
    """Kaynak hipotezlerini doğal Türkçe cümleyle anlatır.

    Puanlar deneysel hipotez puanlarıdır; emisyon katkı payı veya kesin
    kaynak tespiti olarak sunulmaz. Ham Python sözlüğü metne dökülmez.
    """
    parts = [
        f"{_HYPOTHESIS_LABELS_TR.get(key, key)} (deneysel puan {pct})"
        for key, pct in sorted(
            breakdown.items(), key=lambda item: item[1], reverse=True
        )
        if pct > 0
    ]
    if not parts:
        return "belirgin bir kaynak hipotezi öne çıkmadı"
    return "en olasından en az olasına: " + ", ".join(parts)


def build_fallback_municipality_report(
    city: str,
    status_info: dict[str, Any],
    attribution: dict[str, Any],
    interventions: list[dict[str, Any]],
) -> str:
    top_actions = "; ".join(
        f"{item['oneri']} [{item['etiket']}]" for item in interventions[:2]
    )
    return (
        f"{city} Durum ({status_info['level']} | Güven: {attribution['confidence']}): "
        "Deneysel kaynak hipotezi puanlarına göre (emisyon katkı payı "
        f"değildir) {_hypotheses_text_tr(attribution['breakdown'])}. "
        f"Öncelikli öneriler: {top_actions}"
    )


def generate_municipality_report_with_status(
    city: str,
    status_info: dict[str, Any],
    attribution: dict[str, Any],
    patterns: dict[str, Any],
    interventions: list[dict[str, Any]],
) -> tuple[str, str]:
    """
    Belediye raporunu üretir ve (rapor_metni, üretici) döndürür.

    Üretici "gemini" yalnızca Gemini API'den geçerli (boş olmayan) metin
    alındığındadır; anahtar/SDK yoksa, API hata verirse, yanıt boş veya
    geçersizse deterministik şablon kullanılır ve üretici "template"
    döner. API anahtarı hiçbir koşulda metne, loga veya hataya yazılmaz.
    """
    fallback = build_fallback_municipality_report(
        city, status_info, attribution, interventions
    )
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key or not HAS_GENAI_SDK:
        return fallback, "template"

    prompt = (
        f"Sen {city} Belediyesi için çalışan bir hava kalitesi karar destek asistanısın. "
        f"Aşağıdaki veriye dayanarak belediye yönetimi için net, resmi ve eylem odaklı "
        f"tek paragraflık (en fazla 4 cümle) Türkçe durum raporu yaz. Uydurma veri ekleme.\n"
        f"Durum: {status_info['level']} ({status_info['summary']})\n"
        f"Deneysel kaynak hipotezi puanları (emisyon katkı payı DEĞİLDİR, yüzde olarak sunma): {attribution['breakdown']}\n"
        f"Güven Düzeyi: {attribution['confidence']}\n"
        f"Gerekçeler: {attribution['evidence']}\n"
        f"Saatlik Özet: {patterns}\n"
        f"Öncelikli Müdahaleler: {[i['oneri'] for i in interventions[:3]]}"
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            return fallback, "template"
        return text, "gemini"
    except Exception:
        # API hatası / geçersiz yanıt → deterministik şablon. Hata ayrıntısı
        # (ve dolayısıyla anahtar içerebilecek hiçbir metin) dışarı sızmaz.
        return fallback, "template"


def generate_municipality_report(
    city: str,
    status_info: dict[str, Any],
    attribution: dict[str, Any],
    patterns: dict[str, Any],
    interventions: list[dict[str, Any]],
) -> str:
    """
    GEMINI_API_KEY tanımlıysa Gemini API ile belediye raporu üretir;
    tanımlı değilse veya hata alınırsa deterministik yedek raporu döndürür.
    """
    text, _generator = generate_municipality_report_with_status(
        city, status_info, attribution, patterns, interventions
    )
    return text


# ==============================================================================
# 5. ANA PİPELİNE (6 EKRANLIK DASHBOARD ÇIKTISI)
# ==============================================================================
def run_pipeline(city: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    patterns = analyze_hourly_patterns(records)
    attribution = compute_source_attribution(records, patterns)
    status_info = determine_air_status(patterns)
    interventions, sensitive_groups = build_interventions_and_groups(
        status_info, attribution, patterns
    )
    municipality_report = generate_municipality_report(
        city=city,
        status_info=status_info,
        attribution=attribution,
        patterns=patterns,
        interventions=interventions,
    )

    return {
        "city": city,
        "air_quality_status": status_info,
        "screen_2_source_analysis": {
            "breakdown_pct": attribution["breakdown"],
            "dominant_source": attribution["dominant_source"],
            "confidence": attribution["confidence"],
            "evidence": attribution["evidence"],
            "hourly_patterns": patterns,
        },
        "screen_3_interventions": interventions,
        "screen_4_sensitive_groups": sensitive_groups,
        "screen_6_municipality_report": municipality_report,
    }


# ==============================================================================
# 6. TEST SENARYOLARI (MADDE 8)
# ==============================================================================
def get_test_scenarios() -> dict[str, list[dict[str, Any]]]:
    return {
        "sabah_trafik": [
            {
                "hour": 8,
                "is_weekend": False,
                "temp_c": 10,
                "wind_from_deg": 120,
                "wind_speed_ms": 2.0,
                "pm25": 36,
                "pm10": 62,
                "no2": 48,
                "so2": 12,
                "co": 1.3,
            },
            {
                "hour": 9,
                "is_weekend": False,
                "temp_c": 12,
                "wind_from_deg": 130,
                "wind_speed_ms": 2.4,
                "pm25": 29,
                "pm10": 54,
                "no2": 41,
                "so2": 11,
                "co": 1.1,
            },
        ],
        "kis_isinma": [
            {
                "hour": 19,
                "is_weekend": False,
                "temp_c": 3,
                "wind_from_deg": 90,
                "wind_speed_ms": 1.5,
                "pm25": 55,
                "pm10": 88,
                "no2": 24,
                "so2": 18,
                "co": 0.9,
            },
            {
                "hour": 21,
                "is_weekend": False,
                "temp_c": 1,
                "wind_from_deg": 85,
                "wind_speed_ms": 1.2,
                "pm25": 68,
                "pm10": 105,
                "no2": 26,
                "so2": 21,
                "co": 1.0,
            },
        ],
        "sanayi_ruzgar": [
            {
                "hour": 11,
                "is_weekend": False,
                "temp_c": 14,
                "wind_from_deg": 205,
                "wind_speed_ms": 3.5,
                "pm25": 42,
                "pm10": 84,
                "no2": 22,
                "so2": 28,
                "co": 0.7,
            },
            {
                "hour": 13,
                "is_weekend": False,
                "temp_c": 15,
                "wind_from_deg": 195,
                "wind_speed_ms": 3.8,
                "pm25": 46,
                "pm10": 92,
                "no2": 20,
                "so2": 31,
                "co": 0.7,
            },
        ],
    }


if __name__ == "__main__":
    for scenario_name, records in get_test_scenarios().items():
        result = run_pipeline("Karabük", records)
        print(f"=== SENARYO: {scenario_name} ===")
        print(json.dumps(result, ensure_ascii=False, indent=2))
