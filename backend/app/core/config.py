"""Uygulama yapılandırması.

Değerler ortam değişkenleriyle üzerine yazılabilir (testlerde ve dağıtımda
yararlıdır). Open-Meteo Air Quality API anahtar gerektirmez; bu durum
canlı olarak doğrulanmıştır (https://open-meteo.com/en/docs/air-quality-api).
"""

import os


class Settings:
    def __init__(self) -> None:
        # Open-Meteo, ücretsiz ve anahtarsız erişim sunar; API anahtarı yoktur.
        self.open_meteo_base_url = os.getenv(
            "OPEN_METEO_BASE_URL",
            "https://air-quality-api.open-meteo.com/v1/air-quality",
        )
        self.open_meteo_forecast_url = os.getenv(
            "OPEN_METEO_FORECAST_URL",
            "https://api.open-meteo.com/v1/forecast",
        )
        # Karabük il merkezi (Open-Meteo Geocoding API ile doğrulandı).
        self.karabuk_lat = float(os.getenv("KARABUK_LAT", "41.20488"))
        self.karabuk_lon = float(os.getenv("KARABUK_LON", "32.62768"))
        self.timezone = "Europe/Istanbul"
        self.request_timeout = float(os.getenv("OPEN_METEO_TIMEOUT_SECONDS", "10.0"))


settings = Settings()
