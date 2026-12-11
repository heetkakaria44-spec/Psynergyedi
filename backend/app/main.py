"""Central FastAPI application entry point for PSYNERGY AI."""

from __future__ import annotations

import importlib
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, users
from app.contracts.schemas import HealthResponse
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.database.session import check_database_connection, reset_engine_cache

logger = logging.getLogger("psynergy.main")

_TEAMMATE_ROUTER_MODULES: tuple[str, ...] = (
    "app.api.mood",
    "app.api.journal",
    "app.api.dashboard",
    "app.api.voice",
    "app.api.interventions",
    "app.api.assessments",
    "app.api.analytics",
    "app.api.recommendations",
    "app.api.checkins",
)


def _probe_module(module_path: str) -> tuple[bool, str | None]:
    try:
        importlib.import_module(module_path)
        return True, None
    except ModuleNotFoundError as exc:
        if exc.name == module_path or module_path.startswith(f"{exc.name}."):
            return False, "Module not yet integrated"
        return False, f"Missing dependency: {exc.name}"
    except Exception as exc:
        logger.error("Failed to import module %s: %s", module_path, type(exc).__name__)
        return False, f"Import error ({type(exc).__name__})"


def _discover_optional_routers() -> tuple[list[tuple[str, Any]], dict[str, str]]:
    """Import optional core/teammate routers without swallowing broken internal imports."""
    routers: list[tuple[str, Any]] = []
    unavailable: dict[str, str] = {}

    candidate_modules = ("app.api.chat",) + _TEAMMATE_ROUTER_MODULES
    for module_path in candidate_modules:
        try:
            module = importlib.import_module(module_path)
        except ModuleNotFoundError as exc:
            if exc.name == module_path or module_path.startswith(f"{exc.name}."):
                unavailable[module_path] = "Not yet integrated"
            else:
                unavailable[module_path] = f"Missing dependency: {exc.name}"
            continue
        except Exception as exc:
            logger.error("Error loading router module %s: %s", module_path, type(exc).__name__)
            unavailable[module_path] = f"Load error ({type(exc).__name__})"
            continue

        router = getattr(module, "router", None)
        if router is None:
            unavailable[module_path] = "Router attribute 'router' missing"
            continue
        routers.append((module_path, router))

    return routers, unavailable


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    db_ok, db_err = check_database_connection()
    if db_ok:
        logger.info("PSYNERGY AI started (%s) with database connected.", settings.app_env)
    else:
        logger.warning("PSYNERGY AI started (%s) without database: %s", settings.app_env, db_err)
    yield
    reset_engine_cache()


def create_app() -> FastAPI:
    """Construct and configure the PSYNERGY AI FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        description="Multi-Agent Psychological Support and Wellness Platform (Academic Prototype)",
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    # Register core owned routers
    registered_routers: list[str] = []
    for name, core_router in (("app.api.auth", auth.router), ("app.api.users", users.router)):
        application.include_router(core_router, prefix=settings.api_v1_prefix)
        registered_routers.append(name)

    # Register chat and teammate routers when available
    discovered_routers, unavailable_modules = _discover_optional_routers()
    for module_path, module_router in discovered_routers:
        application.include_router(module_router, prefix=settings.api_v1_prefix)
        registered_routers.append(module_path)

    application.state.registered_routers = registered_routers
    application.state.unavailable_modules = unavailable_modules

    def _build_health() -> tuple[int, HealthResponse]:
        db_connected, db_error = check_database_connection()
        ai_ok, _ = _probe_module("app.ai.agents")
        voice_ok, _ = _probe_module("app.api.voice")
        intel_ok, _ = _probe_module("app.intelligence.agents")
        interaction_ok, _ = _probe_module("app.api.mood")

        if not db_connected:
            overall = "unhealthy"
            http_status = status.HTTP_503_SERVICE_UNAVAILABLE
        elif unavailable_modules:
            overall = "degraded"
            http_status = status.HTTP_200_OK
        else:
            overall = "healthy"
            http_status = status.HTTP_200_OK

        payload = HealthResponse(
            status=overall,
            app_name=settings.app_name,
            app_env=settings.app_env,
            database_connected=db_connected,
            database_error=db_error,
            ai_available=ai_ok,
            voice_available=voice_ok,
            intelligence_available=intel_ok,
            interaction_available=interaction_ok,
            registered_routers=list(application.state.registered_routers),
            unavailable_modules=dict(application.state.unavailable_modules),
            timestamp=datetime.now(timezone.utc),
        )
        return http_status, payload

    @application.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check() -> JSONResponse:
        http_status, payload = _build_health()
        return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))

    @application.get(
        f"{settings.api_v1_prefix}/health",
        response_model=HealthResponse,
        tags=["Health"],
    )
    def api_health_check() -> JSONResponse:
        http_status, payload = _build_health()
        return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))

    return application


app = create_app()
