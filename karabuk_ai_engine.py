from __future__ import annotations

import json
import os
from typing import Any

try:
    from google import genai
except ImportError:
    genai = None  # type: ignore


INTERVENTION_POOL: dict[str, list[dict[str, str]]] = {
    "trafik": [
        {
            "baslik": "Sabah ve akşam pik saatlerde toplu taşıma seferlerini sıklaştır",
            "etki": "Yüksek",
            "kolaylik": "Hemen yapılabilir",
        },
        {
            "baslik": "Ana arterlerde trafik sinyalizasyonunu akışa göre optimize et",
            "etki": "Orta",
            "kolaylik": "Hemen yapılabilir",
        },
        {
            "baslik": "Ağır vasıta geçiş saatlerini ve alternatif güzergahları düzenle",
            "etki": "Yüksek",
            "kolaylik": "Uzun vadeli",
        },
    ],
    "isinma": [
        {
            "baslik": "Yüksek emisyonlu yakıt kullanımına karşı mahalle bazlı denetim yap",
            "etki": "Yüksek",
            "kolaylik": "Hemen yapılabilir",
        },
        {
            "baslik": "Soğuk akşam saatlerinde kombi/soba yakım yoğunluğuna göre uyarı geç",
            "etki": "Orta",
            "kolaylik": "Hemen yapılabilir",
        },
        {
            "baslik": "Kirlilik yoğunluğu yüksek mahallelerde doğalgaz dönüşümünü hızlandır",
            "etki": "Yüksek",
            "kolaylik": "Uzun vadeli",
        },
    ],
    "sanayi": [
        {
            "baslik": "Rüzgar yerleşim yerine döndüğünde baca gazı ve filtre kayıtlarını denetle",
            "etki": "Yüksek",
            "kolaylik": "Hemen yapılabilir",
        },
        {
            "baslik": "Sanayi koridoru ile merkez arasındaki tampon yeşil alanı güçlendir",
            "etki": "Orta",
            "kolaylik": "Uzun vadeli",
        },
    ],
    "atik": [
        {
            "baslik": "Rüzgar atık sahasından merkeze eserken saha örtüleme ve koku önlemi al",
            "etki": "Orta",
            "kolaylik": "Hemen yapılabilir",
        },
        {
            "baslik": "Depolama sahası gaz/sızıntı kontrolü ve iyileştirme çalışması yap",
            "etki": "Yüksek",
            "kolaylik": "Uzun vadeli",
        },
    ],
    "belirsiz": [
        {
            "baslik": "Kritik saatlerde istasyon sensör kalibrasyonunu ve veri akışını kontrol et",
            "etki": "Orta",
            "kolaylik": "Hemen yapılabilir",
        },
    ],
}


def _angle_diff(a: float, b: float) -> float:
    diff = abs(a - b) % 360
    return 360 - diff if diff > 180 else diff


def classify_air_quality(latest_record: dict[str, Any]) -> str:
    """Ekran 1 için 5 kademeli hava kalitesi göstergesi."""
    pm25 = float(latest_record.get("pm25", 0))
    pm10 = float(latest_record.get("pm10", 0))
    no2 = float(latest_record.get("no2", 0))
    so2 = float(latest_record.get("so2", 0))

    if pm25 >= 150 or pm10 >= 250 or no2 >= 200 or so2 >= 180:
        return "Tehlikeli"
    if pm25 >= 75 or pm10 >= 120 or no2 >= 120 or so2 >= 100:
        return "Kötü"
    if pm25 >= 35 or pm10 >= 70 or no2 >= 70 or so2 >= 60:
        return "Dikkat"
    if pm25 >= 15 or pm10 >= 35 or no2 >= 35 or so2 >= 30:
        return "Orta"
    return "Temiz"


def build_risk_groups(status_label: str) -> dict[str, Any]:
    """Ekran 4 için hassas gruplar ve tıbbi uyarı notu."""
    high_risk = status_label in {"Dikkat", "Kötü", "Tehlikeli"}
    advice = (
        "Açık havada uzun süreli efor ve yoğun saatlerde dışarı çıkma sınırlandırılmalı."
        if high_risk
        else "Günlük rutin olağan şekilde sürdürülebilir; hassas gruplar ani değişimleri takip etmeli."
    )
    return {
        "disclaimer": "Tıbbi tavsiye değildir.",
        "groups": [
            {"grup": "Çocuklar", "uyari": advice, "oncelik": "Yüksek" if high_risk else "Normal"},
            {"grup": "Yaşlılar", "uyari": advice, "oncelik": "Yüksek" if high_risk else "Normal"},
            {
                "grup": "Astım ve kalp hastaları",
                "uyari": advice if not high_risk else "İlaç/reçete tedbirleri hazır tutulmalı; semptomda sağlık birimine başvurulmalı.",
                "oncelik": "Çok Yüksek" if status_label in {"Kötü", "Tehlikeli"} else ("Yüksek" if high_risk else "Normal"),
            },
        ],
    }


def analyze_pollution(hourly_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Saatlik kirlilik örüntülerini analiz edip kaynak dağılımı, güven ve ipuçları üretir."""
    scores = {"trafik": 0.0, "isinma": 0.0, "sanayi": 0.0, "atik": 0.0}
    clues: list[str] = []
    triggered_rules = 0

    peak_no2_hours: list[int] = []
    cold_evening_hours: list[int] = []
    industrial_wind_hours = 0
    waste_wind_hours = 0
    weekend_hours = sum(1 for r in hourly_records if r.get("is_weekend"))

    for rec in hourly_records:
        hour = int(rec["hour"])
        is_weekend = bool(rec.get("is_weekend", False))
        temp_c = float(rec["temp_c"])
        wind_deg = float(rec["wind_from_deg"])
        pm10 = float(rec["pm10"])
        no2 = float(rec["no2"])
        so2 = float(rec["so2"])
        co = float(rec["co"])

        if not is_weekend and ((7 <= hour <= 9) or (17 <= hour <= 19)) and no2 >= 45:
            scores["trafik"] += 2.0
            peak_no2_hours.append(hour)

        if temp_c <= 10.0 and ((hour >= 18) or (hour <= 2)) and (pm10 >= 55 or co >= 1.2):
            scores["isinma"] += 2.0
            cold_evening_hours.append(hour)

        if so2 >= 30 and _angle_diff(wind_deg, 200.0) <= 45.0:
            scores["sanayi"] += 2.2
            industrial_wind_hours += 1

        if _angle_diff(wind_deg, 330.0) <= 35.0 and (pm10 >= 50 or co >= 1.0):
            scores["atik"] += 1.5
            waste_wind_hours += 1

    if peak_no2_hours:
        triggered_rules += 1
        clues.append(f"İpucu 1: Saat {peak_no2_hours[0]:02d}:00 civarında egzoz gazı (NO2) zirvede.")

    if weekend_hours > 0 and scores["trafik"] > 0:
        clues.append(f"İpucu {len(clues) + 1}: Hafta sonu saatlerinde trafik etkisi daha düşük.")

    if cold_evening_hours:
        triggered_rules += 1
        clues.append(
            f"İpucu {len(clues) + 1}: Düşük sıcaklık ve akşam/gece saatlerinde toz (PM10) ve yanma gazı (CO) yükseliyor."
        )

    if industrial_wind_hours > 0:
        triggered_rules += 1
        clues.append(
            f"İpucu {len(clues) + 1}: Sanayi gazı (SO2) yüksekken rüzgar sanayi yönünden esiyor ({industrial_wind_hours} saat)."
        )

    if waste_wind_hours > 0:
        triggered_rules += 1
        clues.append(
            f"İpucu {len(clues) + 1}: Atık sahası yönünden esen rüzgarla yerel partikül/yanma artışı görülüyor ({waste_wind_hours} saat)."
        )

    raw_total = sum(scores.values())
    if raw_total == 0:
        distribution = {"trafik": 15, "isinma": 15, "sanayi": 15, "atik": 5, "belirsiz": 50}
        clues.append("İpucu 1: Belirgin saatlik veya rüzgar eşiği aşılmadı; pay ağırlıklı belirsiz.")
    else:
        scaled = {k: int(round((v / max(raw_total, 8.0)) * 85)) for k, v in scores.items()}
        used = sum(scaled.values())
        uncertain = max(5, 100 - used)
        diff = 100 - (used + uncertain)
        top_key = max(scaled, key=lambda k: scaled[k])
        scaled[top_key] = max(0, scaled[top_key] + diff)

        distribution = {
            "trafik": scaled["trafik"],
            "isinma": scaled["isinma"],
            "sanayi": scaled["sanayi"],
            "atik": scaled["atik"],
            "belirsiz": uncertain,
        }

    ranked = sorted(distribution.items(), key=lambda x: x[1], reverse=True)
    top_source, top_pct = ranked[0]
    second_pct = ranked[1][1]

    if top_source != "belirsiz" and triggered_rules >= 2 and (top_pct - second_pct) >= 15:
        confidence = "Yüksek"
    elif top_source != "belirsiz" and triggered_rules >= 1 and top_pct >= 25:
        confidence = "Orta"
    else:
        confidence = "Düşük"

    clues.append(f"Sonuç: Baskın kaynak {top_source} (%{top_pct}).")

    return {
        "distribution": distribution,
        "dominant_source": top_source,
        "confidence": confidence,
        "clues": clues,
        "waste_impact_score": min(100, waste_wind_hours * 25),
    }


def prioritize_interventions(analysis_result: dict[str, Any]) -> list[dict[str, str]]:
    """En etkili müdahaleleri çözüm kolaylığına göre sıralar."""
    dist: dict[str, int] = analysis_result["distribution"]
    top_sources = [src for src, pct in sorted(dist.items(), key=lambda x: x[1], reverse=True) if pct > 0][:2]

    cards: list[dict[str, str]] = []
    for src in top_sources:
        for item in INTERVENTION_POOL.get(src, []):
            cards.append({"kaynak": src, **item})

    cards.sort(
        key=lambda c: (
            0 if c["etki"] == "Yüksek" else 1,
            0 if c["kolaylik"] == "Hemen yapılabilir" else 1,
        )
    )
    return cards


def generate_municipality_report(
    city: str,
    status_label: str,
    analysis_result: dict[str, Any],
    interventions: list[dict[str, str]],
) -> str:
    """Gemini API ile belediye için sade ve kısa rapor üretir; anahtar yoksa yedek metin döner."""
    payload = {
        "sehir": city,
        "genel_durum": status_label,
        "kaynak_dagilimi": analysis_result["distribution"],
        "guven_duzeyi": analysis_result["confidence"],
        "gerekceler": analysis_result["clues"],
        "oncelikli_müdahaleler": interventions[:3],
    }

    api_key = os.getenv("GEMINI_API_KEY")
    if genai and api_key:
        client = genai.Client(api_key=api_key)
        prompt = (
            "Sen Karabük Belediyesi için çalışan sade, net ve aksiyon odaklı bir hava kalitesi asistanısın. "
            "Aşağıdaki JSON verisine dayanarak belediye yöneticileri için en fazla 4 maddelik, "
            "teknik jargonsuz, kısa bir durum ve öneri raporu yaz. Veride olmayan hiçbir sayı veya bilgi uydurma.\n\n"
            f"{json.dumps(payload, ensure_ascii=False, indent=2)}"
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        if response.text:
            return response.text.strip()

    top_actions = "; ".join(f"{c['baslik']} [{c['kolaylik']}]" for c in interventions[:2])
    return (
        f"{city} Durum ({status_label} | Güven: {analysis_result['confidence']}): "
        f"Dağılım {analysis_result['distribution']}. Öncelikli öneriler: {top_actions}."
    )


def run_pipeline(city: str, hourly_records: list[dict[str, Any]]) -> dict[str, Any]:
    latest = hourly_records[-1] if hourly_records else {
        "pm25": 10, "pm10": 20, "no2": 20, "so2": 10, "co": 0.4
    }
    status_label = classify_air_quality(latest)
    analysis = analyze_pollution(hourly_records)
    interventions = prioritize_interventions(analysis)
    report = generate_municipality_report(city, status_label, analysis, interventions)

    return {
        "city": city,
        "air_quality_status": status_label,
        "screen_2_source_analysis": analysis,
        "screen_3_interventions": interventions,
        "screen_4_sensitive_groups": build_risk_groups(status_label),
        "screen_6_municipality_report": report,
    }


def get_test_scenarios() -> dict[str, list[dict[str, Any]]]:
    return {
        "sabah_trafik": [
            {"hour": 7, "is_weekend": False, "temp_c": 9, "wind_from_deg": 110, "pm25": 28, "pm10": 42, "no2": 58, "so2": 14, "co": 0.7},
            {"hour": 8, "is_weekend": False, "temp_c": 10, "wind_from_deg": 120, "pm25": 36, "pm10": 48, "no2": 76, "so2": 15, "co": 0.8},
            {"hour": 9, "is_weekend": False, "temp_c": 12, "wind_from_deg": 130, "pm25": 26, "pm10": 40, "no2": 52, "so2": 12, "co": 0.6},
        ],
        "kis_isinma": [
            {"hour": 19, "is_weekend": False, "temp_c": 3, "wind_from_deg": 90, "pm25": 55, "pm10": 78, "no2": 24, "so2": 16, "co": 1.6},
            {"hour": 21, "is_weekend": False, "temp_c": 1, "wind_from_deg": 85, "pm25": 68, "pm10": 92, "no2": 20, "so2": 18, "co": 1.9},
        ],
        "sanayi_ruzgar": [
            {"hour": 11, "is_weekend": False, "temp_c": 14, "wind_from_deg": 205, "pm25": 42, "pm10": 65, "no2": 28, "so2": 48, "co": 0.9},
            {"hour": 13, "is_weekend": False, "temp_c": 15, "wind_from_deg": 195, "pm25": 46, "pm10": 70, "no2": 30, "so2": 55, "co": 1.0},
        ],
    }


if __name__ == "__main__":
    for scenario_name, records in get_test_scenarios().items():
        result = run_pipeline("Karabük", records)
        print(f"=== SENARYO: {scenario_name} ===")
        print(json.dumps(result, ensure_ascii=False, indent=2))