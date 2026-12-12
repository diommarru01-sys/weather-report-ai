"""Paylaşılan test fixture'ları."""

import pytest

from app.core.cache import cache


@pytest.fixture(autouse=True)
def _isolate_cache():
    """Her testi temiz önbellekle başlatır ve bitirir.

    Önbellek testleri dışındaki testlerin birbirini etkilemesini önler;
    TTL/fallback senaryoları öngörülebilir olur.
    """
    cache.clear()
    yield
    cache.clear()
