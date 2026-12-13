"""GET /api/health-guidance (Ekran 4) testleri.

Endpoint statiktir; dış API çağrısı yapılmaz. Sözleşme (contracts.ts
HealthGuidance) alan adları ve içerik kuralları denetlenir.
"""

from fastapi.testclient import TestClient

from app.main import app

ALL_CATEGORIES = {
    "good", "fair", "moderate", "poor", "very_poor", "extremely_poor"
}
ALL_GROUPS = {"children", "elderly", "asthma", "heart_disease"}


def test_health_guidance_contract_shape():
    with TestClient(app) as client:
        response = client.get("/api/health-guidance")

    assert response.status_code == 200
    body = response.json()

    # ApiResponse zarfı
    assert body["ok"] is True
    assert body["usedFallback"] is False
    assert body["error"] is None

    data = body["data"]
    assert set(data.keys()) == {
        "contractVersion", "items", "references", "disclaimerTr",
    }
    assert data["contractVersion"] == "0.1.0"


def test_health_guidance_items_cover_groups_and_categories():
    with TestClient(app) as client:
        response = client.get("/api/health-guidance")

    data = response.json()["data"]
    items = data["items"]
    assert {item["group"] for item in items} == ALL_GROUPS

    for item in items:
        # Her grup için altı EAQI kategorisinin tamamında öneri var
        assert set(item["adviceByCategory"].keys()) == ALL_CATEGORIES
        assert item["labelTr"]
        for advice in item["adviceByCategory"].values():
            assert advice  # boş öneri yok


def test_health_guidance_references_and_disclaimer():
    with TestClient(app) as client:
        response = client.get("/api/health-guidance")

    data = response.json()["data"]
    references = data["references"]
    assert references  # en az bir resmî kaynak
    for reference in references:
        assert reference["title"]
        # Yalnızca tanınmış resmî ana sayfalar; doğrulanmamış derin bağlantı yok
        assert reference["url"].startswith("https://")
        assert reference["url"].count("/") == 2  # şema + host, yol yok

    # Uyarı korunur: tıbbi tavsiye değildir
    assert "tıbbi tavsiye değildir" in data["disclaimerTr"].lower()


def test_health_guidance_asthma_high_risk_note():
    with TestClient(app) as client:
        response = client.get("/api/health-guidance")

    items = {item["group"]: item for item in response.json()["data"]["items"]}
    # Kirlilik yüksek kategorilerde astım/kalp notu eklenir (motor metni)
    for group in ("asthma", "heart_disease"):
        assert "sağlık birimine" in items[group]["adviceByCategory"]["poor"]
    # İyi kategoride ek not yok
    assert "sağlık birimine" not in items["asthma"]["adviceByCategory"]["good"]
    # Çocuklar için ek tıbbi not üretilmez
    assert "sağlık birimine" not in items["children"]["adviceByCategory"]["poor"]
