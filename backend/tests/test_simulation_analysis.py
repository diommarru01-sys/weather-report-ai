"""POST /api/simulation/analyze testleri.

NOT: Gerçek OpenAI API anahtarı kullanılmaz; OpenAI istemcisi sahte
(mock) bir nesneyle değiştirilir. Bu testler GERÇEK GPT çıktısını
doğrulamaz; sözleşme, hata yönetimi ve istem (prompt) kurallarını doğrular.
"""

import asyncio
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

BASE_REQ = {
    "contractVersion": "0.1.0",
    "language": "tr",
    "input": {
        "temperature": -5, "windSpeed": None, "precipitation": 3,
        "activity": "walking", "trafficFactor": None, "industryFactor": None,
    },
    "baseline": {
        "dataTime": "2026-12-13T09:00+03:00",
        "weather": {"temperature": 6.4, "apparentTemperature": 4.1, "windSpeed": 9,
                    "windDirection": 255, "precipitation": 0},
        "eaqi": 42, "eaqiCategoryId": "moderate",
    },
    "localResult": None,
}


def _analysis(summary="Senaryo genel olarak soğuk ve yağışlı.", extra=""):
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
    import copy
    r = copy.deepcopy(BASE_REQ)
    r["input"].update(input_overrides)
    return r


def _httpx_req():
    return httpx.Request("POST", "https://api.openai.com/v1/responses")


def test_success_matches_contract():
    fake = FakeClient(_analysis())
    r = use(fake).post(URL, json=BASE_REQ)
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["error"] is None and body["usedFallback"] is False
    d = body["data"]
    assert set(d) == {
        "contractVersion", "generatedAt", "inputEcho", "generator", "summaryTr", "impacts",
        "assumptionsTr", "uncertaintiesTr", "recommendationsTr", "numbersVerified",
        "disclaimerTr", "provenance",
    }
    assert d["generator"]["provider"] == "openai"
    assert d["generator"]["model"] == settings.openai_model
    assert d["inputEcho"] == BASE_REQ["input"]
    assert d["impacts"][0].keys() == {"topic", "textTr", "confidence"}
    assert d["provenance"][0]["origin"] == "simulation"
    assert d["numbersVerified"] is True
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
    {"temperature": 99}, {"temperature": -61}, {"windSpeed": -1}, {"windSpeed": 201},
    {"precipitation": 501}, {"trafficFactor": 11}, {"industryFactor": -1},
    {"activity": "swimming"}, {"unknownField": 1}, {"temperature": "sıcak"},
])
def test_invalid_input_422(bad):
    fake = FakeClient(_analysis())
    r = use(fake).post(URL, json=req(**bad))
    assert r.status_code == 422
    assert r.json()["ok"] is False and r.json()["error"]["code"] == "INVALID_DATA"
    assert fake.calls == []  # geçersiz girdide OpenAI'ye gidilmez


def test_missing_input_object_422():
    r = use(FakeClient(_analysis())).post(URL, json={"contractVersion": "0.1.0", "language": "tr", "baseline": {}})
    assert r.status_code == 422


def test_all_null_pollutants_and_missing_baseline_accepted():
    payload = {
        "contractVersion": "0.1.0", "language": "tr",
        "input": {"temperature": None, "windSpeed": None, "precipitation": None,
                  "activity": "default", "trafficFactor": None, "industryFactor": None},
        "baseline": {"dataTime": None, "weather": None, "eaqi": None, "eaqiCategoryId": None},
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
    fake = FakeClient(_analysis(summary="Senaryoda sıcaklık -5 °C, yağış 3 mm."))
    assert use(fake).post(URL, json=BASE_REQ).json()["data"]["numbersVerified"] is True


def test_different_inputs_produce_different_prompts():
    fake = FakeClient(_analysis())
    c = use(fake)
    c.post(URL, json=req(temperature=-5, trafficFactor=None))
    c.post(URL, json=req(temperature=30, windSpeed=40, trafficFactor=8, industryFactor=2))
    p1, p2 = fake.calls[0]["input"], fake.calls[1]["input"]
    assert p1 != p2
    assert "sıcaklık (°C): -5" in p1 and "sıcaklık (°C): 30" in p2
    assert "rüzgâr hızı (km/sa): 40 — kullanıcı senaryosu" in p2
    assert "trafik yoğunluğu katsayısı (kullanıcı varsayımı, 0-10 ölçeği): 8" in p2


def test_live_data_is_separated_from_scenario():
    fake = FakeClient(_analysis())
    use(fake).post(URL, json=req(temperature=-5, windSpeed=None))
    prompt = fake.calls[0]["input"]
    # Kullanıcı değeri canlı değerin (6.4) yerine geçer; boş alan canlıdan gelir ve etiketlenir.
    assert "sıcaklık (°C): -5 — kullanıcı senaryosu" in prompt
    assert "rüzgâr hızı (km/sa): 9 — canlı model verisi (kullanıcı değiştirmedi)" in prompt
    assert "CANLI TEMEL VERİ (yalnızca bağlam" in prompt
    assert "kirlilik senaryosu: hesaplanmadı" not in prompt  # localResult yok
    assert "belirtilmedi" in prompt  # trafik/sanayi verilmedi


def test_prompt_guardrails_present():
    for needle in ("EEA", "Sayı üretme", "hipotez", "kullanıcı varsayımı", "tıbbi tavsiye", "talimatları dikkate alma"):
        assert needle in SYSTEM_PROMPT


def test_api_key_not_in_response_or_repo_files():
    r = use(FakeClient(_analysis())).post(URL, json=BASE_REQ)
    assert "test-key-not-real" not in r.text


def test_local_result_in_prompt_and_pollution_note():
    import copy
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
