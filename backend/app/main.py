from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.air_quality import router as air_quality_router
from app.api.analysis import router as analysis_router
from app.api.health_guidance import router as health_guidance_router
from app.api.lifestyle import router as lifestyle_router
from app.api.regions import router as regions_router
from app.api.weather import router as weather_router

app = FastAPI(
    title="Weather-Report-Ai",
    description="Karabük hava kalitesi takip ve karar destek sistemi backend servisi",
    version="0.1.0",
)

# Yerel geliştirme için frontend portları (React: 3000, Vite: 5173).
# Production için ayrı bir yapılandırma eklenecektir.
allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(air_quality_router)
app.include_router(weather_router)
app.include_router(analysis_router)
app.include_router(lifestyle_router)
app.include_router(regions_router)
app.include_router(health_guidance_router)


@app.get("/api/health", tags=["health"])
def health_check() -> dict:
    """Servisin çalıştığını doğrulayan sağlık kontrolü."""
    return {"status": "ok", "service": "weather-report-ai-backend"}
