"""Pydantic schemas for API requests and structured analytics responses."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class DataQualityCheckItem(BaseModel):
    check: str
    result: int | float | str
    detail: str


class DataQualityReport(BaseModel):
    batch_id: str
    dataset_name: str
    status: Literal["PASS", "WARNING", "FAIL"]
    rows_before_cleaning: int
    rows_after_cleaning: int
    duplicate_rows: int
    missing_values: int
    invalid_numeric_values: int
    invalid_amounts: int
    invalid_labels: int
    zero_amount_rows: int
    fraud_rows: int
    legitimate_rows: int
    fraud_percentage: float
    column_count: int
    time_range_seconds: str
    avg_amount: float
    max_amount: float
    checks: list[DataQualityCheckItem]
    cleaning_operations: list[str]
    warnings: list[str] = Field(default_factory=list)


class RuleWeightsConfig(BaseModel):
    high_amount: int = Field(default=20, ge=0, le=100)
    velocity: int = Field(default=25, ge=0, le=100)
    midnight: int = Field(default=15, ge=0, le=100)
    duplicate: int = Field(default=20, ge=0, le=100)
    outlier: int = Field(default=40, ge=0, le=100)


class ProcessPipelineRequest(BaseModel):
    source: Literal["demo", "uploaded"] = "demo"
    weights: RuleWeightsConfig | None = None
    flag_threshold_score: float = Field(default=40.0, ge=1.0, le=200.0)
    midnight_start_hour: int = Field(default=0, ge=0, le=23)
    midnight_end_hour: int = Field(default=5, ge=0, le=23)
    velocity_window_seconds: int = Field(default=300, ge=10, le=3600)
    velocity_min_count: int = Field(default=4, ge=2, le=50)


class RuleTriggerDetail(BaseModel):
    rule_key: str
    rule_name: str
    triggered: bool
    weight: int
    contribution: float
    reason: str


class TransactionSummaryItem(BaseModel):
    transaction_id: int
    tx_time_seconds: float
    tx_timestamp_iso: str
    tx_hour: int
    tx_minute: int
    time_bucket: str
    amount: float
    fraud_label: int
    fraud_flag: int
    risk_score: float
    risk_level: Literal["Low", "Medium", "High", "Critical"]
    rule_high_amount: int
    rule_velocity: int
    rule_midnight: int
    rule_duplicate: int
    rule_outlier: int
    velocity_tx_count: int
    outlier_score: float
    is_duplicate_suspect: int
    triggered_rules: list[str]


class TransactionDetailResponse(TransactionSummaryItem):
    batch_id: str
    tx_day: int
    is_midnight: int
    is_midnight_boundary: int
    velocity_group_key: str
    explanation_summary: str
    rule_breakdown: list[RuleTriggerDetail]


class PaginatedTransactionsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[TransactionSummaryItem]


class ConfusionMatrixMetrics(BaseModel):
    true_positives: int
    true_negatives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float
    accuracy: float
    specificity: float
    fraud_detection_rate: float
    false_positive_rate: float
    has_fraud_labels: bool
    imbalance_note: str


class InsightsSummary(BaseModel):
    transaction_volume_insight: str
    fraud_pattern_insight: str
    time_based_insight: str
    amount_based_insight: str
    rule_performance_insight: str
    data_quality_insight: str


class ExecutiveSummaryResponse(BaseModel):
    batch_id: str
    dataset_name: str
    db_mode: str
    total_transactions: int
    fraud_transactions: int
    legitimate_transactions: int
    fraud_rate_pct: float
    flagged_transactions: int
    flagged_rate_pct: float
    high_risk_transactions: int
    critical_risk_transactions: int
    duplicate_suspect_count: int
    outlier_count: int
    avg_amount: float
    max_amount: float
    metrics: ConfusionMatrixMetrics
    insights: InsightsSummary
    active_thresholds: dict[str, Any]


class UploadResponse(BaseModel):
    filename: str
    rows_detected: int
    columns_detected: int
    preview_rows: list[dict[str, Any]]
    schema_valid: bool
    validation_messages: list[str]
    summary: ExecutiveSummaryResponse
    data_quality: DataQualityReport
