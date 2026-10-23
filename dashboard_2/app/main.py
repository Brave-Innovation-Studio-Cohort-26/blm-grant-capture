"""Entry point for the grant dashboard API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, cron, health, ingestion, opportunities
from app.core.config import get_settings

app = FastAPI(
    title="Brave Like Me Grant Capture API",
    version="0.1.0",
)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    allow_credentials=True,
)
app.include_router(auth.router, prefix="/api")
app.include_router(health.router, prefix="/api")
app.include_router(cron.router, prefix="/api")
app.include_router(opportunities.router, prefix="/api")
app.include_router(ingestion.router, prefix="/api")