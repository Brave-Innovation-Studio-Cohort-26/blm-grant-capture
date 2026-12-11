"""Entry point for the grant dashboard API."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import application_content, application_workspace, applications, auth, cron, grant_imports, health, ingestion, opportunities, pipeline, reports
from app.core.config import Settings, get_settings
from app.core.security import SecurityHeadersMiddleware

PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the API with an explicit, exact-origin CORS allow-list."""

    settings = settings or get_settings()
    app = FastAPI(
        title="Brave Like Me Grant Capture API",
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip()
            for origin in settings.cors_origins.split(",")
            if origin.strip()
        ],
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Accept", "Content-Type"],
        allow_credentials=True,
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.include_router(auth.router, prefix="/api")
    app.include_router(health.router, prefix="/api")
    app.include_router(cron.router, prefix="/api")
    app.include_router(opportunities.router, prefix="/api")
    app.include_router(pipeline.router, prefix="/api")
    app.include_router(ingestion.router, prefix="/api")
    app.include_router(grant_imports.router, prefix="/api")
    app.include_router(applications.router, prefix="/api")
    app.include_router(application_workspace.router, prefix="/api")
    app.include_router(application_content.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    # Locally and in Docker the API serves the dashboard's static files itself.
    # On Vercel, public/ is served by the CDN and is not bundled into the
    # Python function, so mounting it there would crash the function on start.
    if PUBLIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")
    return app


app = create_app()
