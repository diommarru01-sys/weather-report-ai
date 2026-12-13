"""POST /api/simulation/scenario — deterministik senaryo değerlendirmesi testleri.

GPT/OpenAI ÇAĞRISI YAPILMAZ: bu uç nokta harita göstergesini yapay zekâ
olmadan güncellenebilir kılar. Canlı veri çekilmez; hesap saf fonksiyondur.
"""

import copy

from fastapi.testclient import TestClient

from app.main import app
from app.services.lifestyle import EAQI_CATEGORIES

URL = "/api/simulation/scenario"

# /api/simulation/analyze isteğiyle aynı input/baseline nesneleri.
INPUT_ALL_MANUAL = {
    "temperature": -4, "humidity": 85, "windSpeed": 1.5,
    "windDirection": 180, "precipitation": 0,
    "pm2_5": 65, "pm10": 90, "no2": 55, "so2": 30, "co": 900, "o3": 10,
    "trafficFactor": 3, "industryFactor": None,
    "activity": "walking",
}
INPUT_ALL_NULL = {key: None for key in (
    "temperature", "humidity", "windSpeed", "windDirection", "precipitation",
    "pm2_5", "pm10", "no2", "so2", "co", "o3",
    "trafficFactor", "industryFactor",
)}
INPUT_ALL_NULL["activity"] = "default"

BASELINE_FULL = {
    "dataTime": "2026-12-13T09:00+03:00",
    "weather": {"temperature": 6.4, "apparentTemperature": 4.1,
                "windSpeed": 9, "windDirection": 255, "precipitation": 0},
    "humidity": 78,
    "pollutants": {"pm2_5": 21.3, "pm10": 34.2, "no2": 29.1,
                   "so2": None, "co": 305, "o3": None},
    "eaqi": 42,
    "eaqiCategoryId": "moderate",
}
BASELINE_EMPTY = {"dataTime": None, "weather": None, "humidity": None,
                  "pollutants": None, "eaqi": None, "eaqiCategoryId": None}


def _post(input_data, baseline):
    with TestClient(app) as client:
        return client.post(
            URL,
            json={"contractVersion": "0.1.0", "language": "tr",
                  "input": input_data, "baseline": baseline},
        )


def test_manual_pollutants_prevent_scenario_eaqi():
    """Manuel kirletici varken geçerli EAQI hesaplanmaz (null + açıklama)."""
    r = _post(INPUT_ALL_MANUAL, BASELINE_FULL)
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["usedFallback"] is False
    d = body["data"]
    assert set(d.keys()) == {
        "contractVersion", "generatedAt", "inputEcho", "scenarioEaqi",
        "scenarioEaqiCategoryId", "scenarioEaqiMethodTr",
        "scenarioIndicator", "provenance",
    }
    assert d["scenarioEaqi"] is None
    assert d["scenarioEaqiCategoryId"] is None
    # Yöntem metni ortalama süreleri gerekçelendirir
    assert "ortalama süreleriyle" in d["scenarioEaqiMethodTr"]
    assert "yerine geçemez" in d["scenarioEaqiMethodTr"]
    assert d["provenance"][0]["origin"] == "simulation"


def test_unchanged_pollutants_use_live_eaqi():
    """Kirletici değiştirilmediyse canlı model EAQI'si geçerli değerdir."""
    r = _post(INPUT_ALL_NULL, BASELINE_FULL)
    d = r.json()["data"]
    assert d["scenarioEaqi"] == 42
    assert d["scenarioEaqiCategoryId"] == "moderate"
    assert "canlı Open-Meteo model değeri" in d["scenarioEaqiMethodTr"]


def test_no_live_eaqi_returns_null_with_reason():
    r = _post(INPUT_ALL_NULL, BASELINE_EMPTY)
    d = r.json()["data"]
    assert d["scenarioEaqi"] is None
    assert d["scenarioEaqiCategoryId"] is None
    assert "canlı model EAQI değeri yok" in d["scenarioEaqiMethodTr"]


def test_indicator_responds_to_manual_changes():
    """Manuel kirletici değişince deneysel gösterge deterministik değişir."""
    first = _post(INPUT_ALL_MANUAL, BASELINE_FULL).json()["data"]["scenarioIndicator"]
    # PM2.5 65 → bant 60-100 arası → seviye 4; en kötü kirletici pm2_5
    assert first["available"] is True
    assert first["level"] == 4
    assert first["worstPollutant"] == "pm2_5"
    assert first["pollutantLevels"]["pm2_5"] == 4
    assert first["pollutantLevels"]["pm10"] == 3  # 90 → 50-100 bandı
    assert first["pollutantLevels"]["no2"] == 1   # 55 → 40-90 bandı

    # PM2.5 düşürülünce gösterge düşer (deterministik tepki)
    changed = copy.deepcopy(INPUT_ALL_MANUAL)
    changed["pm2_5"] = 5
    second = _post(changed, BASELINE_FULL).json()["data"]["scenarioIndicator"]
    assert second["level"] == 3  # artık pm10 (seviye 3) en kötü
    assert second["worstPollutant"] == "pm10"
    assert second["level"] != first["level"]


def test_indicator_uses_baseline_when_field_null():
    """Boş bırakılan kirletici canlı model değeriyle değerlendirilir."""
    inputs = copy.deepcopy(INPUT_ALL_MANUAL)
    inputs["pm2_5"] = None  # canlı 21.3 → 20-30 bandı → seviye 2
    indicator = _post(inputs, BASELINE_FULL).json()["data"]["scenarioIndicator"]
    assert indicator["pollutantLevels"]["pm2_5"] == 2


def test_indicator_never_presented_as_eaqi():
    """Deneysel gösterge EAQI olarak sunulmaz; etiketler ayrıktır."""
    indicator = _post(INPUT_ALL_MANUAL, BASELINE_FULL).json()["data"]["scenarioIndicator"]
    assert indicator["isEaqi"] is False
    assert "deneysel" in indicator["levelTr"]
    # Seviye etiketleri gerçek EAQI kategori adlarıyla çakışmaz
    eaqi_labels = {label for _cid, label, _lo, _hi in EAQI_CATEGORIES}
    assert indicator["levelTr"] not in eaqi_labels
    # Yöntem metni sınırları belgeler
    assert "EAQI hesabı değildir" in indicator["methodTr"]
    assert "CO" in indicator["methodTr"]  # CO'nun dışlanması açıklanır


def test_indicator_unavailable_without_any_data():
    r = _post(INPUT_ALL_NULL, BASELINE_EMPTY)
    indicator = r.json()["data"]["scenarioIndicator"]
    assert indicator["available"] is False
    assert indicator["value"] is None
    assert indicator["worstPollutant"] is None


def test_works_without_openai_configuration(monkeypatch):
    """OpenAI anahtarı yokken de çalışır (harita için GPT zorunlu değildir)."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "openai_api_key", "")
    r = _post(INPUT_ALL_MANUAL, BASELINE_FULL)
    assert r.status_code == 200
    assert r.json()["data"]["scenarioIndicator"]["available"] is True


def test_invalid_input_422():
    bad = copy.deepcopy(INPUT_ALL_MANUAL)
    bad["pm2_5"] = 1001
    r = _post(bad, BASELINE_FULL)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_DATA"


def test_live_data_not_mutated():
    """Değerlendirme canlı veriyi/istek nesnesini değiştirmez (saf fonksiyon)."""
    from app.models.simulation_analysis import Baseline, SimulationInput
    from app.services.scenario_assessment import assess_scenario

    input_data = SimulationInput.model_validate(INPUT_ALL_MANUAL, by_alias=True)
    baseline = Baseline.model_validate(BASELINE_FULL, by_alias=True)
    before = baseline.model_dump()
    assess_scenario(input_data, baseline)
    assert baseline.model_dump() == before
