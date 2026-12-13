"""Sağlık rehberi rotası.

GET /api/health-guidance — Ekran 4: EAQI kategorisine göre genel, kişiselleştirilmemiş öneriler.

İçerik, Avrupa Çevre Ajansı'nın (EEA) "European Air Quality Index" sağlık
mesajlarından derlenmiştir (kaynak: airindex.eea.europa.eu/AQI/index.html).
EEA yalnızca İKİ hedef kitle için öneri yayımlar: genel nüfus ve hassas
nüfus (solunum sorunu olan yetişkin ve çocuklar, kalp rahatsızlığı olan
yetişkinler). Yaşlılar, astım hastaları veya çocuklar için ayrı resmî
öneri YOKTUR — bu nedenle gruplara EEA önerisi atfedilmez; her grup,
EEA'nın kendisine karşılık gelen hedef kitle metnini ve kapsamı açıklayan
bir notla sunar. Türkçe metinler projenin kendi çevirisidir (frontend
src/components/healthEea.ts ile birebir aynı aile).

Tıbbi tavsiye değildir; yeni tıbbi iddia üretilmez.
"""

from fastapi import APIRouter

from app.models.health import (
    GuidanceReference,
    HealthGuidanceData,
    HealthGuidanceItem,
    HealthGuidanceResponse,
)

router = APIRouter(tags=["health-guidance"])

# EEA sağlık mesajları — genel nüfus ve hassas nüfus (Türkçe çeviri,
# frontend healthEea.ts ile aynı metinler).
_EEA_GENERAL = {
    "good": "Hava kalitesi iyi. Her zamanki açık hava etkinliklerinizin "
    "keyfini çıkarın.",
    "fair": "Her zamanki açık hava etkinliklerinizin keyfini çıkarın.",
    "moderate": "Her zamanki açık hava etkinliklerinizin keyfini çıkarın.",
    "poor": "Gözlerde yanma, öksürük veya boğaz ağrısı gibi belirtiler "
    "yaşıyorsanız açık havadaki yoğun etkinlikleri azaltmayı düşünün.",
    "very_poor": "Gözlerde yanma, öksürük veya boğaz ağrısı gibi belirtiler "
    "yaşıyorsanız açık havadaki yoğun etkinlikleri azaltmayı düşünün.",
    "extremely_poor": "Açık havada fiziksel aktiviteleri azaltın.",
}

_EEA_SENSITIVE = {
    "good": "Hava kalitesi iyi. Her zamanki açık hava etkinliklerinizin "
    "keyfini çıkarın.",
    "fair": "Her zamanki açık hava etkinliklerinizin keyfini çıkarın.",
    "moderate": "Belirti yaşıyorsanız açık havadaki yoğun etkinlikleri "
    "azaltmayı düşünün.",
    "poor": "Özellikle belirti yaşıyorsanız, özellikle açık havada olmak "
    "üzere fiziksel aktiviteleri azaltmayı düşünün.",
    "very_poor": "Özellikle belirti yaşıyorsanız, özellikle açık havada "
    "olmak üzere fiziksel aktiviteleri azaltın.",
    "extremely_poor": "Açık havada fiziksel aktivitelerden kaçının.",
}

# Grup -> EEA hedef kitle eşlemesi. `general`, EEA'nın bu grup için ayrı
# hassas nüfus tanımı yapmadığını gösterir; kapsamı açıklayan not eklenir.
# (EEA'nın hassas nüfus tanımı: solunum sorunu olan yetişkin ve çocuklar,
# kalp rahatsızlığı olan yetişkinler.)
_GROUPS: list[tuple[str, str, str, str | None]] = [
    (
        "children",
        "Çocuklar",
        "sensitive",
        "Not: EEA, yalnızca solunum sorunu olan çocukları hassas nüfus "
        "sayar; diğer çocuklar için genel nüfus önerisi geçerlidir.",
    ),
    (
        "elderly",
        "Yaşlılar",
        "general",
        "Not: EEA rehberi yaşlıları ayrı bir hassas grup olarak "
        "belirtmemektedir; genel nüfus önerisi gösterilir.",
    ),
    (
        "asthma",
        "Astım hastaları",
        "sensitive",
        None,
    ),
    (
        "heart_disease",
        "Kalp hastaları",
        "sensitive",
        None,
    ),
]

_REFERENCES = [
    GuidanceReference(
        title="Avrupa Çevre Ajansı (EEA) — European Air Quality Index, "
        "sağlık mesajları",
        url="https://airindex.eea.europa.eu/AQI/index.html",
    ),
    GuidanceReference(
        title="Dünya Sağlık Örgütü (WHO) — hava kalitesi ve sağlık",
        url="https://www.who.int",
    ),
    GuidanceReference(
        title="T.C. Sağlık Bakanlığı",
        url="https://www.saglik.gov.tr",
    ),
]

_DISCLAIMER_TR = (
    "Bu rehber, EEA'nın hava kalitesi endeksi sağlık mesajlarından derlenen "
    "kişiselleştirilmemiş bir bilgilendirmedir; EEA grup bazında ayrı öneri "
    "yayımlamaz. Tıbbi tavsiye değildir; belirtileriniz kötüleşirse bir "
    "sağlık kuruluşuna başvurabilirsiniz."
)


def _items() -> list[HealthGuidanceItem]:
    items: list[HealthGuidanceItem] = []
    for group_id, label_tr, audience, scope_note in _GROUPS:
        base = _EEA_SENSITIVE if audience == "sensitive" else _EEA_GENERAL
        advice = dict(base)
        if scope_note:
            advice = {
                category: f"{text} {scope_note}"
                for category, text in advice.items()
            }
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

    EEA sağlık mesajlarına dayalı statik içeriktir; resmî istasyon verisine
    veya ölçüme dayanmaz. Tıbbi tavsiye değildir.
    """
    return HealthGuidanceResponse(
        ok=True,
        data=HealthGuidanceData(
            items=_items(),
            references=_REFERENCES,
            disclaimer_tr=_DISCLAIMER_TR,
        ),
    )
