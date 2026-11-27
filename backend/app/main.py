"""FastAPI application entrypoint for Credit Card Transaction & Fraud Pattern Analysis."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_analysis import router as analysis_router
from app.api.routes_metrics import router as metrics_router
from app.api.routes_transactions import router as transactions_router
from app.api.routes_upload import router as upload_router
from app.config import get_settings
from app.services.pipeline import pipeline_state

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    try:
        pipeline_state.ensure_initialized(settings=settings)
        logger.info("Demo dataset initialized: %s", pipeline_state.dataset_name)
    except Exception as exc:
        logger.warning("Deferred initialization (no demo file yet): %s", exc)
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    description=(
        "Rule-Based Fraud Detection, Statistical Outlier Analysis, SQL Transaction Velocity Analysis, "
        "and Interactive Data Analytics Platform."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal error occurred. Check server logs for diagnostics."},
    )


@app.get("/api/health", tags=["Health"])
def health_check() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "dataset_loaded": pipeline_state.processed_df is not None,
        "active_dataset": pipeline_state.dataset_name or None,
        "db_mode": pipeline_state.db_mode,
    }


app.include_router(upload_router)
app.include_router(transactions_router)
app.include_router(metrics_router)
app.include_router(analysis_router)
