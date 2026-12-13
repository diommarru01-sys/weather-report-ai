"""Basit bellek içi kayan pencere hız sınırlayıcı (tek süreç için)."""

import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._clock = clock

    def check(self, key: str, limit: int, window_seconds: float = 60.0) -> float:
        """İzin varsa 0 döner ve isteği sayar; değilse beklenecek saniyeyi döner."""
        now = self._clock()
        hits = self._hits[key]
        while hits and now - hits[0] >= window_seconds:
            hits.popleft()
        if limit > 0 and len(hits) >= limit:
            return max(window_seconds - (now - hits[0]), 1.0)
        hits.append(now)
        return 0.0

    def clear(self) -> None:
        self._hits.clear()


analyze_rate_limiter = RateLimiter()
