"""Önbellek (TTL + fallback) sistemi testleri.

Birim testleri kendi kontrol edilebilir saatli AsyncTTLCache örnekleri
kullanır; endpoint testleri global önbelleğin sahtini (monkeypatch) kullanır.
Gerçek zamanlı bekleme (sleep) yoktur. Dış API çağrıları MockTransport ile
taklit edilir.
"""

import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core import cache as cache_module
from app.core.cache import AsyncTTLCache
from app.main import app
from tests.test_air_quality import (
    _override_dependency,
    _sample_payload,
    _weather_payload,
)
from tests.test_analysis import (
    _analysis_window_air_payload,
    _analysis_window_weather_payload,
)

TTL = 100.0
STALE = 1000.0


class FakeClock:
    """Kontrol edilebilir saat (monotonic yerine geçer)."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def fake_clock(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(cache_module.cache, "clock", clock)
    return clock


def _fetch_once(key: str, cache: AsyncTTLCache, fetch):
    return asyncio.run(cache.get_or_fetch(key, ttl_seconds=TTL, stale_seconds=STALE, fetch=fetch))


# ── Birim testleri: AsyncTTLCache ──────────────────────────────────


def test_first_request_fetches_from_source():
    cache = AsyncTTLCache(clock=FakeClock())
    calls = {"n": 0}

    async def fetch():
        calls["n"] += 1
        return {"value": 42}

    result = _fetch_once("k", cache, fetch)
    assert calls["n"] == 1  # ilk istek dış kaynaktan alır
    assert result.value == {"value": 42}
    assert result.used_fallback is False
    assert result.age_seconds == 0.0


def test_second_request_served_from_cache():
    cache = AsyncTTLCache(clock=FakeClock())
    calls = {"n": 0}

    async def fetch():
        calls["n"] += 1
        return {"value": calls["n"]}

    first = _fetch_once("k", cache, fetch)
    second = _fetch_once("k", cache, fetch)
    assert calls["n"] == 1  # ikinci istek cache'ten
    assert second.value == first.value
    assert second.used_fallback is False


def test_ttl_expiry_refreshes_data():
    clock = FakeClock()
    cache = AsyncTTLCache(clock=clock)
    calls = {"n": 0}

    async def fetch():
        calls["n"] += 1
        return {"value": calls["n"]}

    _fetch_once("k", cache, fetch)
    clock.advance(TTL + 1)  # TTL doldu
    result = _fetch_once("k", cache, fetch)
    assert calls["n"] == 2  # yenilendi
    assert result.value == {"value": 2}
    assert result.used_fallback is False


def test_concurrent_requests_share_single_fetch():
    cache = AsyncTTLCache()
    calls = {"n": 0}

    async def fetch():
        calls["n"] += 1
        await asyncio.sleep(0.02)  # dış çağrı gecikmesi simülasyonu
        return {"value": 1}

    async def main():
        return await asyncio.gather(
            *[
                cache.get_or_fetch(
                    "k", ttl_seconds=TTL, stale_seconds=STALE, fetch=fetch
                )
                for _ in range(6)
            ]
        )

    results = asyncio.run(main())
    assert calls["n"] == 1  # tek dış çağrı
    assert all(r.used_fallback is False for r in results)
    assert all(r.value == {"value": 1} for r in results)


def test_fallback_returns_stale_value_on_error():
    clock = FakeClock()
    cache = AsyncTTLCache(clock=clock)
    state = {"fail": False}

    async def fetch():
        if state["fail"]:
            raise RuntimeError("upstream down")
        return {"time": "2026-12-12T18:00+03:00", "value": 42}

    _fetch_once("k", cache, fetch)
    clock.advance(TTL + 50)  # TTL doldu ama stale penceresi içinde
    state["fail"] = True
    result = _fetch_once("k", cache, fetch)
    assert result.used_fallback is True
    assert result.value["time"] == "2026-12-12T18:00+03:00"  # eski zaman damgası korunur
    assert result.age_seconds == TTL + 50


def test_no_fallback_without_previous_success():
    cache = AsyncTTLCache(clock=FakeClock())

    async def fetch():
        raise RuntimeError("upstream down")

    with pytest.raises(RuntimeError):
        _fetch_once("k", cache, fetch)  # hata aynen yükselir (502/504'e taşınır)


def test_no_fallback_beyond_stale_window():
    clock = FakeClock()
    cache = AsyncTTLCache(clock=clock)
    state = {"fail": False}

    async def fetch():
        if state["fail"]:
            raise RuntimeError("upstream down")
        return {"value": 42}

    _fetch_once("k", cache, fetch)
    clock.advance(TTL + STALE + 1)  # stale penceresi de doldu
    state["fail"] = True
    with pytest.raises(RuntimeError):
        _fetch_once("k", cache, fetch)


def test_errors_are_not_cached():
    cache = AsyncTTLCache(clock=FakeClock())
    state = {"fail": True}

    async def fetch():
        if state["fail"]:
            raise RuntimeError("boom")
        return {"value": 1}

    with pytest.raises(RuntimeError):
        _fetch_once("k", cache, fetch)
    state["fail"] = False
    result = _fetch_once("k", cache, fetch)  # hata saklanmadı, yeniden denendi
    assert result.value == {"value": 1}
    assert result.used_fallback is False


def test_invalid_schema_data_is_not_stored_as_fallback():
    """Doğrulamadan geçmeyen (istisna üreten) yanıtlar asla saklanmaz;
    hatalı yanıt fallback kaynağı da olamaz."""
    clock = FakeClock()
    cache = AsyncTTLCache(clock=clock)
    state = {"bad": True}

    async def fetch():
        if state["bad"]:
            raise ValueError("şema doğrulaması başarısız")
        return {"value": 1}

    with pytest.raises(ValueError):
        _fetch_once("k", cache, fetch)
    clock.advance(TTL * 5)  # süre geçse bile hatalı yanıt fallback olamaz
    with pytest.raises(ValueError):
        _fetch_once("k", cache, fetch)
    state["bad"] = False
    result = _fetch_once("k", cache, fetch)  # kaynak düzelince normal alınır
    assert result.value == {"value": 1}
    assert result.used_fallback is False


def test_cached_values_are_copied():
    """Çağıranın dönen nesneyi değiştirmesi önbelleği etkilemez."""
    cache = AsyncTTLCache(clock=FakeClock())

    async def fetch():
        return {"list": [1, 2]}

    first = _fetch_once("k", cache, fetch)
    first.value["list"].append(99)
    first.value["extra"] = "x"
    second = _fetch_once("k", cache, fetch)
    assert second.value == {"list": [1, 2]}


# ── Endpoint testleri ──────────────────────────────────────────────


def _counting_air_handler(counter: dict, payload):
    def handler(request: httpx.Request) -> httpx.Response:
        counter["n"] += 1
        return httpx.Response(200, json=payload())
    return handler


def _counting_weather_handler(counter: dict, payload):
    def handler(request: httpx.Request) -> httpx.Response:
        counter["n"] += 1
        return httpx.Response(200, json=payload())
    return handler


def _timeout_handler(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("bağlantı zaman aşımı")


def test_air_current_cache_then_fallback(fake_clock):
    air_calls = {"n": 0}
    weather_calls = {"n": 0}

    _override_dependency(
        _counting_air_handler(air_calls, _sample_payload),
        weather_handler=_counting_weather_handler(weather_calls, _weather_payload),
    )
    with TestClient(app) as client:
        first = client.get("/api/air/current")
        assert first.status_code == 200
        assert first.json()["usedFallback"] is False
        assert air_calls["n"] == 1  # ilk istek dış API'den

        second = client.get("/api/air/current")
        assert second.status_code == 200
        assert air_calls["n"] == 1  # ikinci istek cache'ten
        assert second.json()["data"] == first.json()["data"]

        # TTL (600 sn) doldu; fallback penceresi (3600 sn) içinde.
        fake_clock.advance(700)
        _override_dependency(_timeout_handler, weather_handler=_counting_weather_handler(weather_calls, _weather_payload))
        third = client.get("/api/air/current")
        assert third.status_code == 200
        body = third.json()
        assert body["usedFallback"] is True
        # Eski verinin zaman damgası korunur (yeniymiş gibi gösterilmez)
        assert body["data"]["current"]["time"] == first.json()["data"]["current"]["time"]
        # Eskilik quality.warnings üzerinden bildirilir
        assert any("önbellek" in w for w in body["data"]["quality"]["warnings"])


def test_air_current_timeout_without_stale_returns_504(fake_clock):
    _override_dependency(_timeout_handler, weather_handler=_timeout_handler)
    with TestClient(app) as client:
        response = client.get("/api/air/current")
    assert response.status_code == 504
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_history_cache_keys_differ_by_date_range(fake_clock):
    air_calls = {"n": 0}
    _override_dependency(
        _counting_air_handler(air_calls, _sample_payload),
        weather_handler=_counting_weather_handler({"n": 0}, _weather_payload),
    )
    with TestClient(app) as client:
        params_a = {"start_date": "2025-12-01", "end_date": "2025-12-02"}
        params_b = {"start_date": "2025-12-05", "end_date": "2025-12-06"}
        first_a = client.get("/api/air/history", params=params_a)
        first_b = client.get("/api/air/history", params=params_b)
        second_a = client.get("/api/air/history", params=params_a)
        assert first_a.status_code == first_b.status_code == second_a.status_code == 200
        # Farklı tarih aralıkları farklı anahtarlar; aynı aralık cache'ten
        assert air_calls["n"] == 2
        assert second_a.json()["data"] == first_a.json()["data"]


def test_forecast_fallback_on_timeout(fake_clock):
    forecast_calls = {"n": 0}

    def forecast_payload_like(request: httpx.Request) -> httpx.Response:
        forecast_calls["n"] += 1
        from tests.test_air_quality import _forecast_payload
        return httpx.Response(200, json=_forecast_payload())

    _override_dependency(
        forecast_payload_like,
        weather_handler=_counting_weather_handler({"n": 0}, _weather_payload),
    )
    with TestClient(app) as client:
        first = client.get("/api/air/forecast")
        assert first.status_code == 200
        assert first.json()["usedFallback"] is False

        # Tahmin TTL'i 1800 sn; doldu, fallback penceresi (3600) içinde.
        fake_clock.advance(2000)
        _override_dependency(_timeout_handler, weather_handler=_timeout_handler)
        second = client.get("/api/air/forecast")
        assert second.status_code == 200
        body = second.json()
        assert body["usedFallback"] is True
        assert body["data"]["hourly"][0]["time"] == first.json()["data"]["hourly"][0]["time"]
        assert any("önbellek" in w for w in body["data"]["quality"]["warnings"])


def _counting_window_air(counter: dict):
    def handler(request: httpx.Request) -> httpx.Response:
        counter["n"] += 1
        return httpx.Response(200, json=_analysis_window_air_payload(request))
    return handler


def _counting_window_weather(counter: dict):
    def handler(request: httpx.Request) -> httpx.Response:
        counter["n"] += 1
        return httpx.Response(200, json=_analysis_window_weather_payload(request))
    return handler


def test_analysis_and_report_use_shared_cache(fake_clock):
    air_calls = {"n": 0}
    weather_calls = {"n": 0}

    _override_dependency(
        _counting_window_air(air_calls),
        weather_handler=_counting_window_weather(weather_calls),
    )
    with TestClient(app) as client:
        first = client.get("/api/analysis/sources")
        second = client.get("/api/analysis/sources")
        report = client.get("/api/report")
        assert first.status_code == second.status_code == report.status_code == 200
        # Analiz ve rapor endpoint'leri aynı cache'lenmiş veriyi paylaşır
        assert air_calls["n"] == 1
        assert weather_calls["n"] == 1
        assert second.json()["data"] == first.json()["data"]
        assert first.json()["usedFallback"] is False


def test_analysis_fallback_downgrades_confidence(fake_clock):
    _override_dependency(
        _counting_window_air({"n": 0}),
        weather_handler=_counting_window_weather({"n": 0}),
    )
    with TestClient(app) as client:
        fresh = client.get("/api/analysis/sources")
        assert fresh.status_code == 200

        # Analiz penceresi TTL'i 3600 sn; doldu, fallback penceresi
        # (86400 sn) içinde.
        fake_clock.advance(3700)
        _override_dependency(_timeout_handler, weather_handler=_timeout_handler)
        stale = client.get("/api/analysis/sources")
        assert stale.status_code == 200
        stale_body = stale.json()
        assert stale_body["usedFallback"] is True
        # Eski veri olduğu gizlenmez
        assert any(
            "eski veriyle" in w for w in stale_body["data"]["quality"]["warnings"]
        )
        # Güven düzeyi olduğundan yüksek gösterilmez (kademe düşürme)
        rank = {"insufficient": 0, "low": 1, "medium": 2, "high": 3}
        fresh_conf = {
            h["id"]: h["confidence"] for h in fresh.json()["data"]["hypotheses"]
        }
        for hypothesis in stale_body["data"]["hypotheses"]:
            assert rank[hypothesis["confidence"]] <= rank[fresh_conf[hypothesis["id"]]]


def test_report_fallback_marks_stale_data(fake_clock):
    _override_dependency(
        _counting_window_air({"n": 0}),
        weather_handler=_counting_window_weather({"n": 0}),
    )
    with TestClient(app) as client:
        assert client.get("/api/report").status_code == 200
        # Analiz penceresi TTL'i 3600 sn; doldu, fallback içinde.
        fake_clock.advance(3700)
        _override_dependency(_timeout_handler, weather_handler=_timeout_handler)
        stale = client.get("/api/report")
        assert stale.status_code == 200
        assert stale.json()["usedFallback"] is True
        sections = {
            s["id"]: s["bodyTr"] for s in stale.json()["data"]["sections"]
        }
        # Rapor güncel veriymiş gibi konuşmaz
        assert sections["current_status"].startswith("Dikkat")
