from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.air_quality import router as air_quality_router
from app.api.analysis import router as analysis_router
from app.api.health_guidance import router as health_guidance_router
from app.api.lifestyle import router as lifestyle_router
from app.api.regions import router as regions_router
from app.api.scenario_assessment import router as scenario_assessment_router
from app.api.simulation_analysis import error_response
from app.api.simulation_analysis import router as simulation_analysis_router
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
app.include_router(simulation_analysis_router)
app.include_router(scenario_assessment_router)


@app.exception_handler(RequestValidationError)
async def _validation_handler(request: Request, exc: RequestValidationError):
    """Senaryo uçları için 422'yi ApiResponse zarfında döndürür.

    Diğer uçların mevcut FastAPI 422 davranışı korunur.
    """
    if request.url.path in ("/api/simulation/analyze", "/api/simulation/scenario"):
        return error_response(
            422, "INVALID_DATA",
            "Geçersiz senaryo girdisi: değerler izin verilen aralıkta olmalı ve bilinmeyen alan içermemelidir.",
        )
    return await request_validation_exception_handler(request, exc)


@app.get("/api/health", tags=["health"])
def health_check() -> dict:
    """Servisin çalıştığını doğrulayan sağlık kontrolü."""
    return {"status": "ok", "service": "weather-report-ai-backend"}
