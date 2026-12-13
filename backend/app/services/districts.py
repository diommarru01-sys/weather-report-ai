"""Karabük ilçeleri — güvenilir ilçe listesi (tek kaynak).

Koordinatlar Open-Meteo Geocoding API ile doğrulanmıştır (ilçe MERKEZİ
koordinatlarıdır; Open-Meteo model hücresi koordinatları değildir).
regions, lifestyle ve simulation_analysis katmanları bu listeyi paylaşır.
"""

from __future__ import annotations

from typing import Any

DISTRICTS: list[dict[str, Any]] = [
    {"id": "karabuk-merkez", "name": "Karabük Merkez", "lat": 41.20488, "lon": 32.62768},
    {"id": "safranbolu", "name": "Safranbolu", "lat": 41.25083, "lon": 32.69417},
    {"id": "yenice", "name": "Yenice", "lat": 41.19962, "lon": 32.33133},
    {"id": "eskipazar", "name": "Eskipazar", "lat": 40.94298, "lon": 32.53091},
    {"id": "eflani", "name": "Eflani", "lat": 41.42289, "lon": 32.95761},
    {"id": "ovacik", "name": "Ovacık", "lat": 41.07661, "lon": 32.91994},
]


def get_district(district_id: str) -> dict[str, Any] | None:
    """Kimliğe göre güvenilir ilçe kaydını döndürür; yoksa None."""
    return next((d for d in DISTRICTS if d["id"] == district_id), None)
