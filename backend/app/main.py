"""FastAPI application factory and CORS/logging setup."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import ScoutRunner, router
from app.config import Settings, get_settings


def create_app(
    settings: Settings | None = None,
    runner: ScoutRunner | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()

    logging.basicConfig(
        level=getattr(logging, cfg.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description="Evidence-backed AI Talent Market Scout powered by LangGraph and Adzuna.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.runner = runner or ScoutRunner(settings=cfg)
    app.include_router(router)
    return app


app = create_app()
