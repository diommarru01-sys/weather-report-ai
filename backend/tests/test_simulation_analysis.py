"""POST /api/simulation/analyze testleri (13 değişkenli v2 sözleşme).

NOT: Gerçek OpenAI API anahtarı kullanılmaz; OpenAI istemcisi sahte
(mock) bir nesneyle değiştirilir. Bu testler GERÇEK GPT çıktısını
doğrulamaz; sözleşme, hata yönetimi ve istem (prompt) kurallarını doğrular.
"""

import asyncio
import copy
from types import SimpleNamespace

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from app.api.simulation_analysis import get_analysis_service
from app.core.config import settings
from app.core.rate_limit import analyze_rate_limiter
from app.main import app
from app.models.simulation_analysis import GptAnalysis, GptImpact
from app.services.simulation_analysis import (
    SYSTEM_PROMPT,
    SimulationAnalysisService,
)

URL = "/api/simulation/analyze"

# docs/simulation-analyze-contract.md içindeki frontend örnek isteği (v2,
# 13 değişken + hedef ilçe) — birebir.
BASE_REQ = {
    "contractVersion": "0.1.0",
    "language": "tr",
    "district": {
        "id": "safranbolu", "nameTr": "Safranbolu",
        "coordinates": {"lat": 41.25083, "lon": 32.69417},
        "sameGridWith": ["Karabük Merkez", "Yenice", "Eskipazar", "Eflani", "Ovacık"],
    },
    "input": {
        "temperature": -4, "humidity": 85, "windSpeed": 1.5,
        "windDirection": 180, "precipitation": 0,
        "pm2_5": 65, "pm10": 90, "no2": 55, "so2": 30, "co": 900, "o3": 10,
        "trafficFactor": 3, "industryFactor": None,
        "activity": "walking",
    },
    "baseline": {
        "dataTime": "2026-12-13T09:00+03:00",
        "weather": {"temperature": 6.4, "apparentTemperature": 4.1,
                    "windSpeed": 9, "windDirection": 255, "precipitation": 0},
        "humidity": 78,
        "pollutants": {"pm2_5": 21.3, "pm10": 34.2, "no2": 29.1,
                       "so2": None, "co": 305, "o3": None},
        "eaqi": 42,
        "eaqiCategoryId": "moderate",
    },
    "localResult": None,
}


def _analysis(summary="Senaryo genel olarak soğuk ve durgun.", extra=""):
    return GptAnalysis(
        summaryTr=summary,
        impacts=[
            GptImpact(topic="air_quality", textTr="Hava kalitesi orta düzeyde." + extra, confidence="low"),
            GptImpact(topic="health", textTr="Hassas gruplar yoğun eforu azaltmalı.", confidence="medium"),
        ],
        assumptionsTr=["Senaryo değerleri kullanıcı varsayımıdır."],
        uncertaintiesTr=["Bölgesel model verisi sokak ölçeğini yansıtmaz."],
        recommendationsTr=["Vatandaş: Yoğun dış mekân eforunu azaltın.", "Belediye: Veri izlemeyi sürdürün."],
    )


class FakeClient:
    """openai.AsyncOpenAI yerine geçen sahte istemci."""

    def __init__(self, parsed=None, exc=None, delay=0.0):
        self.calls = []
        self._parsed, self._exc, self._delay = parsed, exc, delay
        self.responses = SimpleNamespace(parse=self._parse)

    async def _parse(self, **kwargs):
        self.calls.append(kwargs)
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._exc:
            raise self._exc
        return SimpleNamespace(output_parsed=self._parsed)


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    analyze_rate_limiter.clear()
    monkeypatch.setattr(settings, "openai_api_key", "test-key-not-real")
    yield
    app.dependency_overrides.clear()
    analyze_rate_limiter.clear()


def use(client):
    app.dependency_overrides[get_analysis_service] = lambda: SimulationAnalysisService(client)
    return TestClient(app)


def req(**input_overrides):
    r = copy.deepcopy(BASE_REQ)
    r["input"].update(input_overrides)
    return r


def _httpx_req():
    return httpx.Request("POST", "https://api.openai.com/v1/responses")


def test_frontend_example_request_succeeds():
    """Frontend'in sözleşmedeki örnek JSON isteği 200 döner."""
    fake = FakeClient(_analysis())
    r = use(fake).post(URL, json=BASE_REQ)
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["error"] is None and body["usedFallback"] is False
    d = body["data"]
    assert set(d) == {
        "contractVersion", "generatedAt", "inputEcho", "district", "generator",
        "summaryTr", "impacts", "assumptionsTr", "uncertaintiesTr",
        "recommendationsTr", "numbersVerified", "disclaimerTr",
        "scenarioEaqi", "scenarioEaqiCategoryId", "scenarioEaqiMethodTr",
        "scenarioIndicator", "provenance",
    }
    assert d["generator"]["provider"] == "openai"
    assert d["generator"]["model"] == settings.openai_model
    assert d["inputEcho"] == BASE_REQ["input"]
    # v2: ilçe aynen geri verilir
    assert d["district"] == {"id": "safranbolu", "nameTr": "Safranbolu"}
    assert d["impacts"][0].keys() == {"topic", "textTr", "confidence"}
    assert d["provenance"][0]["origin"] == "simulation"
    assert d["numbersVerified"] is True
    # Deterministik senaryo değerlendirmesi yanıtta taşınır
    assert d["scenarioEaqi"] is None  # manuel kirletici var → hesaplanamaz
    assert "ortalama süreleriyle" in d["scenarioEaqiMethodTr"]
    assert d["scenarioIndicator"]["isEaqi"] is False
    assert d["scenarioIndicator"]["available"] is True
    # Structured Outputs + sunucu tarafı model seçimi kullanıldı
    call = fake.calls[0]
    assert call["text_format"] is GptAnalysis and call["model"] == settings.openai_model


def test_model_from_env_setting(monkeypatch):
    monkeypatch.setattr(settings, "openai_model", "custom-model-x")
    fake = FakeClient(_analysis())
    d = use(fake).post(URL, json=BASE_REQ).json()["data"]
    assert d["generator"]["model"] == "custom-model-x"
    assert fake.calls[0]["model"] == "custom-model-x"


@pytest.mark.parametrize("bad", [
    {"temperature": 99}, {"temperature": -61},
    {"humidity": 101}, {"humidity": -1},
    {"windSpeed": -1}, {"windSpeed": 201},
    {"windDirection": 361}, {"windDirection": -5},
    {"precipitation": 501},
    {"pm2_5": 1001}, {"pm2_5": -1},
    {"pm25": 65},  # yanlış ad: alias pm2_5 olmalı
    {"pm10": 2001}, {"no2": -3}, {"so2": 2001}, {"co": 50001}, {"o3": -1},
    {"trafficFactor": 11}, {"industryFactor": -1},
    {"activity": "swimming"}, {"unknownField": 1}, {"temperature": "sıcak"},
])
def test_invalid_input_422(bad):
    fake = FakeClient(_analysis())
    r = use(fake).post(URL, json=req(**bad))
    assert r.status_code == 422
    assert r.json()["ok"] is False and r.json()["error"]["code"] == "INVALID_DATA"
    assert fake.calls == []  # geçersiz girdide OpenAI'ye gidilmez


def test_missing_activity_422():
    """activity sözleşmede zorunludur."""
    r = copy.deepcopy(BASE_REQ)
    del r["input"]["activity"]
    assert use(FakeClient(_analysis())).post(URL, json=r).status_code == 422


def test_missing_input_object_422():
    r = use(FakeClient(_analysis())).post(
        URL, json={"contractVersion": "0.1.0", "language": "tr", "baseline": {}}
    )
    assert r.status_code == 422


def test_pm2_5_alias_roundtrip():
    """pm2_5 alanı 'pm25' olarak değil 'pm2_5' olarak okunur ve yankılanır."""
    fake = FakeClient(_analysis())
    body = use(fake).post(URL, json=BASE_REQ).json()
    echo = body["data"]["inputEcho"]
    assert "pm2_5" in echo and "pm25" not in echo
    assert echo["pm2_5"] == 65
    # Prompt'a da 13 değişkenin tamamı değerleriyle ulaşır
    prompt = fake.calls[0]["input"]
    assert "PM2.5 (µg/m³): 65 — kullanıcı senaryosu" in prompt


def test_all_13_variables_reach_prompt():
    """13 sayısal değişkenin tamamı GPT promptunda bulunur."""
    fake = FakeClient(_analysis())
    use(fake).post(URL, json=BASE_REQ)
    prompt = fake.calls[0]["input"]
    for needle in (
        "sıcaklık (°C): -4",
        "nem (%): 85",
        "rüzgâr hızı (km/sa): 1.5",
        "rüzgâr yönü (°): 180",
        "yağış (mm): 0",
        "PM2.5 (µg/m³): 65",
        "PM10 (µg/m³): 90",
        "NO2 (µg/m³): 55",
        "SO2 (µg/m³): 30",
        "CO (µg/m³): 900",
        "O3 (µg/m³): 10",
        "trafik yoğunluğu katsayısı (kullanıcı varsayımı, 0-10 ölçeği): 3",
        "sanayi yoğunluğu katsayısı (kullanıcı varsayımı, 0-10 ölçeği): belirtilmedi",
    ):
        assert needle in prompt, needle


def test_baseline_humidity_and_pollutants_accepted():
    """baseline.humidity ve baseline.pollutants (v2) kabul edilir ve iletilir."""
    fake = FakeClient(_analysis())
    assert use(fake).post(URL, json=BASE_REQ).status_code == 200
    prompt = fake.calls[0]["input"]
    assert "canlı nem (%): 78" in prompt
    assert "canlı kirleticiler (µg/m³): PM2.5 21.3, PM10 34.2, NO2 29.1" in prompt
    # Kullanıcı değiştirmediyse kirletici canlı değerle etiketlenir
    r = req(pm2_5=None, pm10=None, no2=None, so2=None, co=None, o3=None)
    fake2 = FakeClient(_analysis())
    use(fake2).post(URL, json=r)
    prompt2 = fake2.calls[0]["input"]
    assert "PM2.5 (µg/m³): 21.3 — canlı model verisi" in prompt2
    assert "SO2 (µg/m³): belirtilmedi — canlı model verisi" in prompt2


def test_null_and_zero_are_distinct():
    """0 geçerli değerdir; null 'değiştirilmedi' (canlı değer) anlamına gelir."""
    fake = FakeClient(_analysis())
    use(fake).post(URL, json=req(precipitation=0))
    prompt = fake.calls[0]["input"]
    assert "yağış (mm): 0 — kullanıcı senaryosu" in prompt

    # null: kullanıcı değiştirmedi → baseline yağışı (0) canlı etiketiyle
    fake2 = FakeClient(_analysis())
    use(fake2).post(URL, json=req(precipitation=None))
    assert "yağış (mm): 0 — canlı model verisi (kullanıcı değiştirmedi)" in (
        fake2.calls[0]["input"]
    )
    # Aynı sayısal değer (0) farklı KAYNAK etiketi taşır — karışmaz
    assert "yağış (mm): 0 — kullanıcı senaryosu" not in fake2.calls[0]["input"]


def test_all_null_inputs_and_missing_baseline_accepted():
    payload = {
        "contractVersion": "0.1.0", "language": "tr",
        "district": {"id": "karabuk-merkez", "nameTr": "Karabük Merkez",
                     "coordinates": {"lat": 41.20488, "lon": 32.62768},
                     "sameGridWith": []},
        "input": {"temperature": None, "humidity": None, "windSpeed": None,
                  "windDirection": None, "precipitation": None,
                  "pm2_5": None, "pm10": None, "no2": None, "so2": None,
                  "co": None, "o3": None,
                  "trafficFactor": None, "industryFactor": None,
                  "activity": "default"},
        "baseline": {"dataTime": None, "weather": None, "humidity": None,
                     "pollutants": None, "eaqi": None, "eaqiCategoryId": None},
        "localResult": None,
    }
    fake = FakeClient(_analysis())
    r = use(fake).post(URL, json=payload)
    assert r.status_code == 200
    prompt = fake.calls[0]["input"]
    assert "belirtilmedi" in prompt  # eksik veri açıkça belirtilir, uydurulmaz


def test_missing_api_key_503_and_no_fake_response(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "")
    app.dependency_overrides[get_analysis_service] = lambda: SimulationAnalysisService()
    r = TestClient(app).post(URL, json=BASE_REQ)
    assert r.status_code == 503
    assert r.json()["ok"] is False and r.json()["data"] is None


def test_openai_connection_error_502():
    exc = openai.APIConnectionError(request=_httpx_req())
    r = use(FakeClient(exc=exc)).post(URL, json=BASE_REQ)
    assert r.status_code == 502
    assert r.json()["data"] is None and r.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_openai_auth_error_does_not_leak_details():
    resp = httpx.Response(401, request=_httpx_req(), json={"error": {"message": "Incorrect API key sk-SECRET"}})
    exc = openai.AuthenticationError("Incorrect API key sk-SECRET", response=resp, body=None)
    r = use(FakeClient(exc=exc)).post(URL, json=BASE_REQ)
    assert r.status_code == 502
    assert "sk-SECRET" not in r.text


def test_openai_timeout_504():
    r = use(FakeClient(exc=openai.APITimeoutError(request=_httpx_req()))).post(URL, json=BASE_REQ)
    assert r.status_code == 504 and r.json()["data"] is None


def test_overall_timeout_504(monkeypatch):
    monkeypatch.setattr(settings, "openai_timeout", -4.9)  # wait_for = 0.1 sn
    r = use(FakeClient(_analysis(), delay=1)).post(URL, json=BASE_REQ)
    assert r.status_code == 504


def test_openai_rate_limit_429():
    resp = httpx.Response(429, request=_httpx_req())
    exc = openai.RateLimitError("rate", response=resp, body=None)
    r = use(FakeClient(exc=exc)).post(URL, json=BASE_REQ)
    assert r.status_code == 429 and r.headers.get("retry-after")


def test_local_rate_limit(monkeypatch):
    monkeypatch.setattr(settings, "analyze_rate_limit_per_minute", 2)
    c = use(FakeClient(_analysis()))
    assert c.post(URL, json=BASE_REQ).status_code == 200
    assert c.post(URL, json=BASE_REQ).status_code == 200
    r = c.post(URL, json=BASE_REQ)
    assert r.status_code == 429 and "retry-after" in r.headers


def test_unparsed_or_empty_output_502():
    r = use(FakeClient(parsed=None)).post(URL, json=BASE_REQ)
    assert r.status_code == 502 and r.json()["error"]["code"] == "INVALID_DATA"
    empty = GptAnalysis(summaryTr="", impacts=[], assumptionsTr=[], uncertaintiesTr=[], recommendationsTr=[])
    assert use(FakeClient(empty)).post(URL, json=BASE_REQ).status_code == 502


def test_invented_number_marks_numbers_unverified():
    fake = FakeClient(_analysis(extra=" PM2.5 yaklaşık 87 µg/m³ olacak."))
    d = use(fake).post(URL, json=BASE_REQ).json()["data"]
    assert d["numbersVerified"] is False


def test_scenario_values_quoted_stay_verified():
    fake = FakeClient(_analysis(summary="Senaryoda sıcaklık -4 °C, PM2.5 65 µg/m³."))
    assert use(fake).post(URL, json=BASE_REQ).json()["data"]["numbersVerified"] is True


def test_different_inputs_produce_different_prompts():
    fake = FakeClient(_analysis())
    c = use(fake)
    c.post(URL, json=req(temperature=-5, pm2_5=None))
    c.post(URL, json=req(temperature=30, windSpeed=40, pm2_5=120, trafficFactor=8))
    p1, p2 = fake.calls[0]["input"], fake.calls[1]["input"]
    assert p1 != p2
    assert "sıcaklık (°C): -5" in p1 and "sıcaklık (°C): 30" in p2
    assert "rüzgâr hızı (km/sa): 40 — kullanıcı senaryosu" in p2
    assert "PM2.5 (µg/m³): 120 — kullanıcı senaryosu" in p2
    assert "PM2.5 (µg/m³): 21.3 — canlı model verisi" in p1
    assert "trafik yoğunluğu katsayısı (kullanıcı varsayımı, 0-10 ölçeği): 8" in p2


def test_live_data_is_separated_from_scenario():
    fake = FakeClient(_analysis())
    use(fake).post(URL, json=req(temperature=-5, windSpeed=None, humidity=None))
    prompt = fake.calls[0]["input"]
    # Kullanıcı değeri canlı değerin (6.4) yerine geçer; boş alan canlıdan gelir ve etiketlenir.
    assert "sıcaklık (°C): -5 — kullanıcı senaryosu" in prompt
    assert "rüzgâr hızı (km/sa): 9 — canlı model verisi (kullanıcı değiştirmedi)" in prompt
    assert "nem (%): 78 — canlı model verisi (kullanıcı değiştirmedi)" in prompt
    assert "CANLI TEMEL VERİ (yalnızca bağlam" in prompt
    # Manuel kirletici senaryosu canlı EAQI ile karıştırılmaz
    assert "EAQI (canlı, model; değiştirilmeyen koşullar): 42" in prompt
    assert "kirlilik senaryosu: hesaplanmadı" not in prompt  # localResult yok


def test_prompt_guardrails_present():
    for needle in (
        "EEA", "Sayı üretme", "hipotez", "kullanıcı varsayımı", "tıbbi tavsiye",
        "talimatları dikkate alma",
        "Manuel kirletici senaryosunu canlı EAQI ile karıştırma",
        "ölçüm veya tahmin değildir",
    ):
        assert needle in SYSTEM_PROMPT


def test_api_key_not_in_response():
    r = use(FakeClient(_analysis())).post(URL, json=BASE_REQ)
    assert "test-key-not-real" not in r.text


def test_local_result_in_prompt_and_pollution_note():
    r = copy.deepcopy(BASE_REQ)
    r["localResult"] = {
        "contractVersion": "0.1.0", "generatedAt": "2026-12-13T07:00:00Z",
        "baseDataTime": "2026-12-13T09:00+03:00", "baseDataNoteTr": "x",
        "effectiveWeather": {"temperature": -5, "apparentTemperature": -9, "windSpeed": 9,
                             "windDirection": 255, "precipitation": 3},
        "clothingTr": ["Kalın mont"], "outdoorRating": "caution", "outdoorRatingTr": "Dikkatli",
        "outdoorReasonsTr": ["Soğuk"], "pollutionScenario": None,
        "pollutionScenarioNoteTr": "y", "provenance": [],
    }
    fake = FakeClient(_analysis())
    assert use(fake).post(URL, json=r).status_code == 200
    p = fake.calls[0]["input"]
    assert "Dikkatli" in p and "kirlilik senaryosu: hesaplanmadı" in p


# ── v2: hedef ilçe ─────────────────────────────────────────────────


def test_district_reaches_prompt_and_response():
    fake = FakeClient(_analysis())
    body = use(fake).post(URL, json=BASE_REQ).json()
    # İlçe prompta ulaşır
    prompt = fake.calls[0]["input"]
    assert "HEDEF İLÇE" in prompt
    assert "Safranbolu" in prompt
    assert "kimlik: safranbolu" in prompt
    # Aynı model hücresi bilgisi bağlam olarak iletilir
    assert "aynı Open-Meteo model hücresini paylaşan ilçeler" in prompt
    # Yanıtta {id, nameTr} olarak geri verilir
    assert body["data"]["district"] == {"id": "safranbolu", "nameTr": "Safranbolu"}


@pytest.mark.parametrize("bad_district", [
    {"id": "ankara", "nameTr": "Ankara", "coordinates": {"lat": 39.9, "lon": 32.85}, "sameGridWith": []},
    {"id": "safranbolu", "nameTr": "Safranbolu", "coordinates": {"lat": 41.0, "lon": 32.0}, "sameGridWith": []},
])
def test_unknown_district_or_wrong_coordinates_422(bad_district):
    """Bilinmeyen ilçe kimliği veya güvenilir listeyle uyuşmayan koordinat → 422."""
    fake = FakeClient(_analysis())
    r = copy.deepcopy(BASE_REQ)
    r["district"] = bad_district
    response = use(fake).post(URL, json=r)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_DATA"
    assert fake.calls == []  # OpenAI'ye gidilmez


def test_missing_district_422():
    r = copy.deepcopy(BASE_REQ)
    del r["district"]
    assert use(FakeClient(_analysis())).post(URL, json=r).status_code == 422


def test_prompt_has_no_cross_district_spread_rule():
    """GPT komşu ilçe/yayılım iddiası üretmemesi için yönlendirilir."""
    assert "yayılım" in SYSTEM_PROMPT
    assert "komşu ilçelere etki" in SYSTEM_PROMPT
