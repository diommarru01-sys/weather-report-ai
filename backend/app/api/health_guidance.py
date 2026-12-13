"""Sağlık rehberi rotası.

GET /api/health-guidance — Ekran 4: hassas gruplar için EAQI kategorisine
göre genel, kişiselleştirilmemiş öneriler. İçerik statiktir; mevcut proje
metinlerinden (lifestyle dış ortam uyarıları ve karabuk_ai_engine
hassas grup önerileri) derlenmiştir. Yeni tıbbi iddia üretilmez;
tıbbi tavsiye değildir.

Not: Sözleşmede örneklenen src/components/healthEea.ts dosyası bu depoda
bulunmuyor; rehber contracts.ts HealthGuidance yapısına göre üretilmiştir.
"""

from fastapi import APIRouter

from app.models.health import (
    GuidanceReference,
    HealthGuidanceData,
    HealthGuidanceItem,
    HealthGuidanceResponse,
)

router = APIRouter(tags=["health-guidance"])

# EAQI kategorisine göre genel dış ortam önerisi — lifestyle servisindeki
# mevcut _OUTDOOR_WARNINGS metinleriyle aynı içerik.
_ADVICE_BY_CATEGORY = {
    "good": "Hava kalitesi iyi; dış ortam aktiviteleri için kısıtlama gerekmiyor.",
    "fair": "Hava kalitesi orta; hassas gruplar uzun süreli yoğun eforu sınırlayabilir.",
    "moderate": (
        "Hava kalitesi hassas gruplar için sağlıksız; çocuklar, yaşlılar ve "
        "astım/kalp hastaları dış ortamda uzun süreli eforu kısıtlamalı."
    ),
    "poor": "Hava kalitesi sağlıksız; dış ortam eforu herkes için sınırlandırılmalı.",
    "very_poor": (
        "Hava kalitesi çok sağlıksız; mümkünse içeride kalın, dış efordan kaçının."
    ),
    "extremely_poor": (
        "Hava kalitesi tehlikeli; dış ortam aktivitelerinden kaçınılmalı."
    ),
}

# Astım/kalp hastaları için ek not — karabuk_ai_engine.build_risk_groups
# içindeki mevcut öneri metni; kirlilik yüksekken geçerlidir.
_ASTHMA_HEART_HIGH_NOTE = (
    "İlaç/reçete tedbirleri hazır tutulmalı; semptomda sağlık birimine "
    "başvurulmalı."
)

_HIGH_RISK_CATEGORIES = ("poor", "very_poor", "extremely_poor")

_GROUPS: list[tuple[str, str]] = [
    ("children", "Çocuklar"),
    ("elderly", "Yaşlılar"),
    ("asthma", "Astım hastaları"),
    ("heart_disease", "Kalp hastaları"),
]

_REFERENCES = [
    GuidanceReference(
        title="Dünya Sağlık Örgütü (WHO) — hava kalitesi ve sağlık",
        url="https://www.who.int",
    ),
    GuidanceReference(
        title="Avrupa Çevre Ajansı (EEA) — hava kalitesi",
        url="https://www.eea.europa.eu",
    ),
    GuidanceReference(
        title="T.C. Sağlık Bakanlığı",
        url="https://www.saglik.gov.tr",
    ),
]

_DISCLAIMER_TR = (
    "Bu rehber genel bilgilendirme amaçlıdır; tıbbi tavsiye değildir. "
    "Öneriler kişiselleştirilmemiştir ve hassas grupları genel olarak ele alır."
)


def _items() -> list[HealthGuidanceItem]:
    items: list[HealthGuidanceItem] = []
    for group_id, label_tr in _GROUPS:
        advice = dict(_ADVICE_BY_CATEGORY)
        if group_id in ("asthma", "heart_disease"):
            for category_id in _HIGH_RISK_CATEGORIES:
                advice[category_id] = (
                    advice[category_id] + " " + _ASTHMA_HEART_HIGH_NOTE
                )
        items.append(
            HealthGuidanceItem(
                group=group_id,
                label_tr=label_tr,
                advice_by_category=advice,
            )
        )
    return items


@router.get("/api/health-guidance", response_model=HealthGuidanceResponse)
def read_health_guidance() -> HealthGuidanceResponse:
    """Hassas gruplar için EAQI kategorisine göre genel sağlık rehberi.

    Statik içeriktir; resmî istasyon verisine veya ölçüme dayanmaz.
    Tıbbi tavsiye değildir.
    """
    return HealthGuidanceResponse(
        ok=True,
        data=HealthGuidanceData(
            items=_items(),
            references=_REFERENCES,
            disclaimer_tr=_DISCLAIMER_TR,
        ),
    )
