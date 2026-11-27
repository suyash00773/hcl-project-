"""End-to-end processing pipeline orchestrator and in-memory state cache."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import Settings, get_settings, load_dataset_config, resolve_project_path
from app.database import init_database, persist_processed_batch
from app.schemas.fraud import (
    DataQualityReport,
    ExecutiveSummaryResponse,
    ProcessPipelineRequest,
)
from app.services.data_cleaning import DataValidationError, clean_and_validate_dataframe
from app.services.evaluation import evaluate_predictions, generate_insights_summary
from app.services.feature_engineering import engineer_features
from app.services.fraud_rules import apply_fraud_rules

logger = logging.getLogger(__name__)


class PipelineState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.raw_df: pd.DataFrame | None = None
        self.dataset_name: str = ""
        self.processed_df: pd.DataFrame | None = None
        self.quality_report: DataQualityReport | None = None
        self.summary: ExecutiveSummaryResponse | None = None
        self.active_metadata: dict[str, Any] = {}
        self.db_mode: str = "SQLite Analytical Engine (Oracle-Compatible Star Schema)"

    def run_pipeline(
        self,
        raw_df: pd.DataFrame,
        dataset_name: str,
        params: ProcessPipelineRequest | None = None,
        settings: Settings | None = None,
        persist_exports: bool = True,
    ) -> tuple[ExecutiveSummaryResponse, DataQualityReport]:
        cfg = settings or get_settings()
        dataset_cfg = load_dataset_config()
        req = params or ProcessPipelineRequest()

        with self._lock:
            cleaning_out = clean_and_validate_dataframe(
                raw_df=raw_df,
                dataset_name=dataset_name,
                config=dataset_cfg,
            )
            feat_df = engineer_features(
                df=cleaning_out.cleaned_df,
                config=dataset_cfg,
                midnight_start_hour=req.midnight_start_hour,
                midnight_end_hour=req.midnight_end_hour,
            )

            weights_override = req.weights.model_dump() if req.weights else None
            scored_df, active_meta = apply_fraud_rules(
                df=feat_df,
                config=dataset_cfg,
                weights_override=weights_override,
                flag_threshold_score=req.flag_threshold_score,
                velocity_window_seconds=req.velocity_window_seconds,
                velocity_min_count=req.velocity_min_count,
            )

            metrics = evaluate_predictions(scored_df)
            insights = generate_insights_summary(scored_df, metrics, cleaning_out.quality_report)

            db_mode = init_database(cfg)
            persist_processed_batch(
                df=scored_df,
                batch_id=cleaning_out.quality_report.batch_id,
                dataset_name=dataset_name,
                quality_stats=cleaning_out.quality_report.model_dump(),
                settings=cfg,
            )

            if persist_exports:
                _write_exports(scored_df, cfg)

            total_tx = len(scored_df)
            fraud_tx = int((scored_df["fraud_label"] == 1).sum())
            legit_tx = int((scored_df["fraud_label"] == 0).sum())
            flagged_tx = int((scored_df["fraud_flag"] == 1).sum())

            summary = ExecutiveSummaryResponse(
                batch_id=cleaning_out.quality_report.batch_id,
                dataset_name=dataset_name,
                db_mode=db_mode,
                total_transactions=total_tx,
                fraud_transactions=fraud_tx,
                legitimate_transactions=legit_tx,
                fraud_rate_pct=round((fraud_tx / total_tx) * 100.0, 4) if total_tx else 0.0,
                flagged_transactions=flagged_tx,
                flagged_rate_pct=round((flagged_tx / total_tx) * 100.0, 2) if total_tx else 0.0,
                high_risk_transactions=int((scored_df["risk_level"] == "High").sum()),
                critical_risk_transactions=int((scored_df["risk_level"] == "Critical").sum()),
                duplicate_suspect_count=int((scored_df["is_duplicate_suspect"] == 1).sum()),
                outlier_count=int((scored_df["rule_outlier"] == 1).sum()),
                avg_amount=round(float(scored_df["Amount"].mean()), 2),
                max_amount=round(float(scored_df["Amount"].max()), 2),
                metrics=metrics,
                insights=insights,
                active_thresholds={
                    **active_meta,
                    "midnight_start_hour": req.midnight_start_hour,
                    "midnight_end_hour": req.midnight_end_hour,
                },
            )

            self.raw_df = raw_df.copy()
            self.dataset_name = dataset_name
            self.processed_df = scored_df
            self.quality_report = cleaning_out.quality_report
            self.summary = summary
            self.active_metadata = active_meta
            self.db_mode = db_mode

            return summary, cleaning_out.quality_report

    def load_demo_dataset(
        self,
        params: ProcessPipelineRequest | None = None,
        settings: Settings | None = None,
    ) -> tuple[ExecutiveSummaryResponse, DataQualityReport]:
        cfg = settings or get_settings()
        demo_path = resolve_project_path(cfg.demo_dataset_path)
        if not demo_path.exists():
            raise DataValidationError(
                f"Demo dataset not found at {demo_path}. Run data/prepare_dataset.py first."
            )
        raw_df = pd.read_csv(demo_path)
        return self.run_pipeline(
            raw_df=raw_df,
            dataset_name=demo_path.name,
            params=params,
            settings=cfg,
            persist_exports=True,
        )

    def ensure_initialized(self, settings: Settings | None = None) -> None:
        if self.processed_df is None or self.summary is None or self.quality_report is None:
            self.load_demo_dataset(settings=settings)


def _write_exports(scored_df: pd.DataFrame, settings: Settings) -> None:
    cleaned_path = resolve_project_path(settings.cleaned_dataset_path)
    cleaned_path.parent.mkdir(parents=True, exist_ok=True)

    powerbi_path = resolve_project_path(settings.powerbi_export_path)
    powerbi_path.parent.mkdir(parents=True, exist_ok=True)

    export_cols = [
        "transaction_id",
        "tx_time_seconds",
        "tx_timestamp_iso",
        "tx_day",
        "tx_hour",
        "tx_minute",
        "time_bucket",
        "is_midnight",
        "is_midnight_boundary",
        "Amount",
        "amount_tier",
        "fraud_label",
        "fraud_flag",
        "risk_score",
        "risk_level",
        "rule_high_amount",
        "rule_velocity",
        "rule_midnight",
        "rule_duplicate",
        "rule_outlier",
        "velocity_tx_count",
        "outlier_score",
        "is_duplicate_suspect",
        "velocity_group_key",
        "triggered_rules_text",
        "explanation_summary",
    ]
    available_cols = [c for c in export_cols if c in scored_df.columns]
    scored_df[available_cols].to_csv(cleaned_path, index=False)

    # Power BI export adds explicit readable dimensions & KPI flags
    pbi_df = scored_df[available_cols].copy()
    pbi_df["actual_status"] = pbi_df["fraud_label"].map({0: "Legitimate", 1: "Fraud"})
    pbi_df["predicted_status"] = pbi_df["fraud_flag"].map({0: "Not Flagged", 1: "Flagged"})
    pbi_df["confusion_outcome"] = "True Negative"
    pbi_df.loc[(pbi_df["fraud_flag"] == 1) & (pbi_df["fraud_label"] == 1), "confusion_outcome"] = "True Positive"
    pbi_df.loc[(pbi_df["fraud_flag"] == 1) & (pbi_df["fraud_label"] == 0), "confusion_outcome"] = "False Positive"
    pbi_df.loc[(pbi_df["fraud_flag"] == 0) & (pbi_df["fraud_label"] == 1), "confusion_outcome"] = "False Negative"
    pbi_df.to_csv(powerbi_path, index=False)


pipeline_state = PipelineState()
