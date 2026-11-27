"""Executive summary, confusion matrix metrics, and data-quality reporting routes."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.fraud import (
    ConfusionMatrixMetrics,
    DataQualityReport,
    ExecutiveSummaryResponse,
)
from app.services.pipeline import pipeline_state

router = APIRouter(prefix="/api", tags=["Metrics & Quality"])


@router.get("/summary", response_model=ExecutiveSummaryResponse)
def get_summary() -> ExecutiveSummaryResponse:
    pipeline_state.ensure_initialized()
    assert pipeline_state.summary is not None
    return pipeline_state.summary


@router.get("/metrics", response_model=ConfusionMatrixMetrics)
def get_metrics() -> ConfusionMatrixMetrics:
    pipeline_state.ensure_initialized()
    assert pipeline_state.summary is not None
    return pipeline_state.summary.metrics


@router.get("/data-quality", response_model=DataQualityReport)
def get_data_quality() -> DataQualityReport:
    pipeline_state.ensure_initialized()
    assert pipeline_state.quality_report is not None
    return pipeline_state.quality_report
