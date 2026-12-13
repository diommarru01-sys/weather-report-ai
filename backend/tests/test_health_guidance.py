"""GET /api/health-guidance (Ekran 4) testleri — EEA uyumu.

Endpoint statiktir; dış API çağrısı yapılmaz. İçerik, EEA'nın hava kalitesi
endeksi sağlık mesajlarından (airindex.eea.europa.eu) derlenir: genel nüfus
ve hassas nüfus ayrımı korunur, EEA'nın tanımlamadığı gruplara resmî öneri
atfedilmez. Tıbbi tavsiye değildir.
"""

from fastapi.testclient import TestClient

from app.main import app

ALL_CATEGORIES = {
    "good", "fair", "moderate", "poor", "very_poor", "extremely_poor"
}
ALL_GROUPS = {"children", "elderly", "asthma", "heart_disease"}


def _get_guidance() -> dict:
    with TestClient(app) as client:
        response = client.get("/api/health-guidance")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["usedFallback"] is False
    assert body["error"] is None
    return body["data"]


def _items_by_group(data: dict) -> dict:
    return {item["group"]: item for item in data["items"]}


def test_health_guidance_contract_shape():
    data = _get_guidance()
    assert set(data.keys()) == {
        "contractVersion", "items", "references", "disclaimerTr",
    }
    assert data["contractVersion"] == "0.1.0"


def test_health_guidance_items_cover_groups_and_categories():
    data = _get_guidance()
    items = data["items"]
    assert {item["group"] for item in items} == ALL_GROUPS

    for item in items:
        # Her grup için altı EAQI kategorisinin tamamında öneri var
        assert set(item["adviceByCategory"].keys()) == ALL_CATEGORIES
        assert item["labelTr"]
        for advice in item["adviceByCategory"].values():
            assert advice  # boş öneri yok


def test_health_guidance_eea_low_categories_no_restrictions():
    """İyi/makul: EEA 'olağan etkinlikler' önerisi; kısıtlama yönergesi yok."""
    data = _get_guidance()
    items = _items_by_group(data)
    for group in ("children", "asthma", "heart_disease"):
        for category in ("good", "fair"):
            advice = items[group]["adviceByCategory"][category]
            assert "keyfini çıkarın" in advice
            for directive in ("azaltın", "kaçının", "erteleyin"):
                assert directive not in advice


def test_health_guidance_eea_sensitive_escalation():
    """Hassas nüfus önerileri kategori kötüleştikçe EEA'ya uygun sertleşir."""
    data = _get_guidance()
    advice = _items_by_group(data)["asthma"]["adviceByCategory"]
    assert "azaltmayı düşünün" in advice["moderate"]
    assert "azaltmayı düşünün" in advice["poor"]
    assert "azaltın" in advice["very_poor"]
    assert "kaçının" in advice["extremely_poor"]


def test_health_guidance_elderly_gets_general_population_advice():
    """EEA yaşlıları ayrı tanımlamaz → genel nüfus metni + açık kapsam notu."""
    data = _get_guidance()
    elderly = _items_by_group(data)["elderly"]["adviceByCategory"]
    asthma = _items_by_group(data)["asthma"]["adviceByCategory"]
    # Aşırı kötü: genel nüfus 'azaltın', hassas nüfus 'kaçının'
    assert "azaltın" in elderly["extremely_poor"]
    assert "kaçının" not in elderly["extremely_poor"]
    assert "kaçının" in asthma["extremely_poor"]
    # Kapsam notu EEA referansı taşır (gruba öneri atfedilmez)
    assert "EEA" in elderly["good"]
    assert "ayrı bir hassas grup" in elderly["good"]


def test_health_guidance_children_scope_note():
    """Çocuklar: EEA yalnızca solunum sorunu olan çocukları hassas sayar."""
    data = _get_guidance()
    advice = _items_by_group(data)["children"]["adviceByCategory"]
    assert "solunum sorunu olan çocukları" in advice["good"]
    # Not, EEA metniyle birlikte taşınır
    assert "keyfini çıkarın" in advice["good"]


def test_health_guidance_no_medical_directives():
    """Rehberde tıbbi yönlendirme veya gereğinden kesin iddia yok."""
    data = _get_guidance()
    joined = " ".join(
        advice
        for item in data["items"]
        for advice in item["adviceByCategory"].values()
    )
    for phrase in ("İlaç", "reçete", "başvurulmalı", "zorunlu", "kesinlikle"):
        assert phrase not in joined


def test_health_guidance_references_and_disclaimer():
    data = _get_guidance()
    references = data["references"]
    assert references  # en az bir resmî kaynak
    eea = next(
        r for r in references
        if "Avrupa Çevre Ajansı" in r["title"] or "EEA" in r["title"]
    )
    # EEA hava kalitesi endeksi resmî sayfası
    assert eea["url"].startswith("https://airindex.eea.europa.eu")
    for reference in references:
        assert reference["title"]
        assert reference["url"].startswith("https://")

    # Uyarı korunur: tıbbi tavsiye değildir; EEA kaynağı belirtilir
    assert "tıbbi tavsiye değildir" in data["disclaimerTr"].lower()
    assert "EEA" in data["disclaimerTr"]
