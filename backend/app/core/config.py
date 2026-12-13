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
        # Gemini rapor üretimi için zaman aşımı (saniye). Bu süre aşılırsa
        # deterministik şablon rapora geçilir.
        self.gemini_timeout_seconds = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "15.0"))

        # ── OpenAI (POST /api/simulation/analyze) ──
        # Anahtar yalnızca sunucu ortam değişkeninden okunur; koda yazılmaz,
        # istemciye gönderilmez, loglanmaz.
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-5-mini").strip()
        self.openai_timeout = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "30"))
        self.openai_max_retries = int(os.getenv("OPENAI_MAX_RETRIES", "1"))
        self.openai_max_output_tokens = int(os.getenv("OPENAI_MAX_OUTPUT_TOKENS", "3000"))
        # İstemci (IP) başına dakikada en fazla bu kadar analiz isteği.
        self.analyze_rate_limit_per_minute = int(os.getenv("ANALYZE_RATE_LIMIT_PER_MINUTE", "6"))

        # Önbellek TTL süreleri (saniye)
        self.cache_ttl_air_current = int(os.getenv("CACHE_TTL_AIR_CURRENT", "600"))
        self.cache_ttl_weather_current = int(os.getenv("CACHE_TTL_WEATHER_CURRENT", "600"))
        self.cache_ttl_forecast = int(os.getenv("CACHE_TTL_FORECAST", "1800"))
        self.cache_ttl_history = int(os.getenv("CACHE_TTL_HISTORY", "3600"))
        self.cache_ttl_weather_hourly = int(os.getenv("CACHE_TTL_WEATHER_HOURLY", "1800"))
        # Fallback (stale) pencereleri: güncel veri ve tahminler için en
        # fazla 60 dk, geçmiş veri için en fazla 24 saat eski başarılı veri.
        self.cache_fallback_current = int(os.getenv("CACHE_FALLBACK_CURRENT", "3600"))
        self.cache_fallback_history = int(os.getenv("CACHE_FALLBACK_HISTORY", "86400"))


settings = Settings()
