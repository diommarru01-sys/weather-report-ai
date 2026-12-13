"""Bellek içi asenkron TTL önbelleği ve paylaşılan veri yardımcıları.

Davranış kuralları:
- Aynı anahtara eşzamanlı istekler tek bir dış API çağrısını paylaşır
  (single-flight, anahtar başına kilit).
- Yalnızca başarılı doğrulanmış yanıtlar saklanır; hatalar asla
  önbelleklenmez.
- TTL dolduğunda yenileme denenir; başarısız olursa sınırlı bir stale
  penceresi içinde daha önce başarılı alınmış veri fallback olarak
  döndürülür (``used_fallback=True``). Stale penceresi dışındaysa orijinal
  hata yeniden yükseltilir.
- Saklanan ve döndürülen değerler derin kopyalanır; çağıranın nesneyi
  sonradan değiştirmesi önbelleği etkilemez.

Redis/dış veritabanı kullanılmaz; standart kütüphane yeterlidir.
"""

from __future__ import annotations

import asyncio
import copy
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Generic, TypeVar

from app.core.config import settings

T = TypeVar("T")


def format_age(seconds: float) -> str:
    """Saniyeyi Türkçe kısa süre metnine çevirir."""
    seconds = max(0.0, float(seconds))
    if seconds < 60:
        return f"{int(seconds)} saniye"
    return f"{int(seconds // 60)} dakika"


@dataclass
class CacheResult(Generic[T]):
    """Önbellek sonucu: değer, fallback kullanılıp kullanılmadığı ve yaşı."""

    value: T
    used_fallback: bool
    age_seconds: float


class _Entry:
    __slots__ = ("value", "fetched_at")

    def __init__(self, value: Any, fetched_at: float) -> None:
        self.value = value
        self.fetched_at = fetched_at


class AsyncTTLCache:
    """Basit bellek içi TTL önbelleği (tek uçuş + stale fallback).

    ``clock`` testlerde kontrol edilebilir saat sağlar; üretimde
    ``time.monotonic`` kullanılır.
    """

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self.clock: Callable[[], float] = clock or time.monotonic
        self._entries: dict[str, _Entry] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def clear(self) -> None:
        """Tüm önbelleği temizler (testler için)."""
        self._entries.clear()
        self._locks.clear()

    async def get_or_fetch(
        self,
        key: str,
        *,
        ttl_seconds: float,
        stale_seconds: float,
        fetch: Callable[[], Awaitable[T]],
    ) -> CacheResult[T]:
        """Değeri önbellekten döndürür; yoksa/eskiyse ``fetch`` ile alır."""
        now = self.clock()
        entry = self._entries.get(key)
        if entry is not None and now - entry.fetched_at < ttl_seconds:
            return CacheResult(copy.deepcopy(entry.value), False, now - entry.fetched_at)

        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            # Kilit beklenirken başka bir istek yenilemiş olabilir.
            now = self.clock()
            entry = self._entries.get(key)
            if entry is not None and now - entry.fetched_at < ttl_seconds:
                return CacheResult(
                    copy.deepcopy(entry.value), False, now - entry.fetched_at
                )
            try:
                value = await fetch()
            except Exception:
                # Hata önbelleklenmez; sınırlı stale penceresi içinde
                # önceki başarılı veri fallback olarak sunulabilir.
                if entry is not None:
                    age = now - entry.fetched_at
                    if age < ttl_seconds + stale_seconds:
                        return CacheResult(copy.deepcopy(entry.value), True, age)
                raise
            self._entries[key] = _Entry(copy.deepcopy(value), now)
            return CacheResult(value, False, 0.0)


# Uygulama genelinde tek önbellek örneği.
cache = AsyncTTLCache()


def _location_key() -> str:
    """Konumu (Karabük koordinatları) anahtara dahil eder."""
    return f"{settings.karabuk_lat:.4f}:{settings.karabuk_lon:.4f}"


async def get_cached_air_current(service: Any) -> CacheResult[Any]:
    """Güncel hava kalitesi (TTL 10 dk, fallback 60 dk)."""
    return await cache.get_or_fetch(
        f"air:current:{_location_key()}",
        ttl_seconds=settings.cache_ttl_air_current,
        stale_seconds=settings.cache_fallback_current,
        fetch=service.get_current,
    )


async def get_cached_air_forecast(service: Any) -> CacheResult[Any]:
    """48 saatlik tahmin (TTL 30 dk, fallback 60 dk)."""
    return await cache.get_or_fetch(
        f"air:forecast:{_location_key()}",
        ttl_seconds=settings.cache_ttl_forecast,
        stale_seconds=settings.cache_fallback_current,
        fetch=service.get_forecast,
    )


async def get_cached_air_history(
    service: Any, start_date: str, end_date: str
) -> CacheResult[Any]:
    """Geçmiş seri (TTL 60 dk, fallback 24 saat); anahtar tarih aralığı içerir."""
    key = f"air:history:{_location_key()}:{start_date}:{end_date}"

    async def fetch() -> Any:
        return await service.get_history(start_date, end_date)

    return await cache.get_or_fetch(
        key,
        ttl_seconds=settings.cache_ttl_history,
        stale_seconds=settings.cache_fallback_history,
        fetch=fetch,
    )


async def get_cached_weather_current(service: Any) -> CacheResult[Any]:
    """Güncel meteoroloji (TTL 10 dk, fallback 60 dk)."""
    return await cache.get_or_fetch(
        f"weather:current:{_location_key()}",
        ttl_seconds=settings.cache_ttl_weather_current,
        stale_seconds=settings.cache_fallback_current,
        fetch=service.get_current,
    )


async def get_cached_weather_history(
    service: Any, start_date: str, end_date: str
) -> CacheResult[Any]:
    """Geçmiş saatlik meteoroloji (TTL 60 dk, fallback 24 saat).

    AI analiz penceresi için; anahtar tarih aralığı içerir, böylece
    farklı pencereler birbirinin verisini paylaşmaz.
    """
    key = f"weather:history:{_location_key()}:{start_date}:{end_date}"

    async def fetch() -> Any:
        return await service.get_hourly_range(start_date, end_date)

    return await cache.get_or_fetch(
        key,
        ttl_seconds=settings.cache_ttl_history,
        stale_seconds=settings.cache_fallback_history,
        fetch=fetch,
    )


async def get_cached_weather_forecast(service: Any) -> CacheResult[Any]:
    """Saatlik meteoroloji tahmini (TTL 30 dk, fallback 60 dk)."""
    return await cache.get_or_fetch(
        f"weather:forecast:{_location_key()}",
        ttl_seconds=settings.cache_ttl_weather_hourly,
        stale_seconds=settings.cache_fallback_current,
        fetch=service.get_hourly_forecast,
    )


async def get_cached_region_air_current(
    service: Any, district_id: str
) -> CacheResult[Any]:
    """İlçe bazlı güncel hava kalitesi; /api/regions/compare ile aynı anahtar."""
    return await cache.get_or_fetch(
        f"air:current:region:{district_id}",
        ttl_seconds=settings.cache_ttl_air_current,
        stale_seconds=settings.cache_fallback_current,
        fetch=service.get_current,
    )


async def get_cached_region_weather_current(
    service: Any, district_id: str
) -> CacheResult[Any]:
    """İlçe bazlı güncel meteoroloji; /api/regions/compare ile aynı anahtar."""
    return await cache.get_or_fetch(
        f"weather:current:region:{district_id}",
        ttl_seconds=settings.cache_ttl_weather_current,
        stale_seconds=settings.cache_fallback_current,
        fetch=service.get_current,
    )
