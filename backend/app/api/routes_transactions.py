"""Transaction search, filtering, pagination, and explainable detail routes."""

from __future__ import annotations

import math
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.database import query_dicts
from app.schemas.fraud import (
    PaginatedTransactionsResponse,
    RuleTriggerDetail,
    TransactionDetailResponse,
    TransactionSummaryItem,
)
from app.services.pipeline import pipeline_state

router = APIRouter(prefix="/api", tags=["Transactions"])

ALLOWED_SORT_COLUMNS = {
    "transaction_id": "ft.transaction_id",
    "tx_time_seconds": "ft.tx_time_seconds",
    "amount": "ft.amount",
    "risk_score": "ft.risk_score",
    "fraud_label": "ft.fraud_label",
    "fraud_flag": "ft.fraud_flag",
}


def _split_rules(rules_text: str | None) -> list[str]:
    if not rules_text or rules_text == "None":
        return []
    return [item.strip() for item in rules_text.split(",") if item.strip()]


@router.get("/transactions", response_model=PaginatedTransactionsResponse)
def list_transactions(
    fraud_label: int | None = Query(default=None, ge=0, le=1),
    fraud_flag: int | None = Query(default=None, ge=0, le=1),
    risk_level: str | None = Query(default=None),
    min_amount: float | None = Query(default=None, ge=0),
    max_amount: float | None = Query(default=None, ge=0),
    hour: int | None = Query(default=None, ge=0, le=23),
    rule: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="risk_score"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
) -> PaginatedTransactionsResponse:
    pipeline_state.ensure_initialized()

    where_clauses: list[str] = []
    params: list[Any] = []

    if fraud_label is not None:
        where_clauses.append("ft.fraud_label = ?")
        params.append(fraud_label)
    if fraud_flag is not None:
        where_clauses.append("ft.fraud_flag = ?")
        params.append(fraud_flag)
    if risk_level and risk_level != "All":
        where_clauses.append("ft.risk_level = ?")
        params.append(risk_level)
    if min_amount is not None:
        where_clauses.append("ft.amount >= ?")
        params.append(min_amount)
    if max_amount is not None:
        where_clauses.append("ft.amount <= ?")
        params.append(max_amount)
    if hour is not None:
        where_clauses.append("dt.tx_hour = ?")
        params.append(hour)

    rule_column_map = {
        "high_amount": "ft.rule_high_amount = 1",
        "velocity": "ft.rule_velocity = 1",
        "midnight": "ft.rule_midnight = 1",
        "duplicate": "ft.rule_duplicate = 1",
        "outlier": "ft.rule_outlier = 1",
    }
    if rule and rule in rule_column_map:
        where_clauses.append(rule_column_map[rule])

    if search and search.strip():
        q = search.strip()
        if q.isdigit():
            where_clauses.append("(CAST(ft.transaction_id AS TEXT) LIKE ? OR ft.triggered_rules_text LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        else:
            where_clauses.append("(ft.triggered_rules_text LIKE ? OR ft.risk_level LIKE ? OR dt.time_bucket LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    sort_col = ALLOWED_SORT_COLUMNS.get(sort_by, "ft.risk_score")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"

    count_rows = query_dicts(
        f"""
        SELECT COUNT(*) AS cnt
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        """,
        tuple(params),
    )
    total = int(count_rows[0]["cnt"]) if count_rows else 0
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size

    rows = query_dicts(
        f"""
        SELECT
            ft.transaction_id,
            ft.tx_time_seconds,
            ft.tx_timestamp_iso,
            dt.tx_hour,
            dt.tx_minute,
            dt.time_bucket,
            ft.amount,
            ft.fraud_label,
            ft.fraud_flag,
            ft.risk_score,
            ft.risk_level,
            ft.rule_high_amount,
            ft.rule_velocity,
            ft.rule_midnight,
            ft.rule_duplicate,
            ft.rule_outlier,
            ft.velocity_tx_count,
            ft.outlier_score,
            ft.is_duplicate_suspect,
            ft.triggered_rules_text
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        ORDER BY {sort_col} {direction}, ft.transaction_id ASC
        LIMIT ? OFFSET ?
        """,
        tuple(params + [page_size, offset]),
    )

    items = [
        TransactionSummaryItem(
            **{k: v for k, v in row.items() if k != "triggered_rules_text"},
            triggered_rules=_split_rules(row.get("triggered_rules_text")),
        )
        for row in rows
    ]

    return PaginatedTransactionsResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )


@router.get("/transactions/{transaction_id}", response_model=TransactionDetailResponse)
def get_transaction_detail(transaction_id: int) -> TransactionDetailResponse:
    pipeline_state.ensure_initialized()

    rows = query_dicts(
        """
        SELECT
            ft.*,
            dt.tx_day,
            dt.tx_hour,
            dt.tx_minute,
            dt.time_bucket,
            dt.is_midnight,
            dt.is_midnight_boundary
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        WHERE ft.transaction_id = ?
        """,
        (transaction_id,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"Transaction ID {transaction_id} was not found.")

    row = rows[0]
    meta = pipeline_state.active_metadata or {}
    weights = meta.get(
        "weights",
        {"high_amount": 25, "velocity": 30, "midnight": 15, "duplicate": 20, "outlier": 20},
    )
    high_thresh = meta.get("high_amount_threshold", 0.0)
    vel_win = meta.get("velocity_window_seconds", 300)
    dup_win = meta.get("duplicate_window_seconds", 120)

    breakdown = [
        RuleTriggerDetail(
            rule_key="high_amount",
            rule_name="High Value Transaction",
            triggered=bool(row["rule_high_amount"]),
            weight=int(weights["high_amount"]),
            contribution=float(weights["high_amount"] if row["rule_high_amount"] else 0),
            reason=(
                f"Amount ${row['amount']:,.2f} meets/exceeds statistical threshold ${high_thresh:,.2f}."
                if row["rule_high_amount"]
                else f"Amount ${row['amount']:,.2f} is below high-value threshold ${high_thresh:,.2f}."
            ),
        ),
        RuleTriggerDetail(
            rule_key="velocity",
            rule_name="Velocity Anomaly",
            triggered=bool(row["rule_velocity"]),
            weight=int(weights["velocity"]),
            contribution=float(weights["velocity"] if row["rule_velocity"] else 0),
            reason=(
                f"Detected {row['velocity_tx_count']} cohort transactions within {vel_win}s sliding window."
                if row["rule_velocity"]
                else f"Cohort velocity ({row['velocity_tx_count']} tx in {vel_win}s) is within normal limits."
            ),
        ),
        RuleTriggerDetail(
            rule_key="midnight",
            rule_name="Midnight / Unusual Time",
            triggered=bool(row["rule_midnight"]),
            weight=int(weights["midnight"]),
            contribution=float(weights["midnight"] if row["rule_midnight"] else 0),
            reason=(
                f"Occurred at {row['tx_hour']:02d}:{row['tx_minute']:02d} inside configurable late-night risk window."
                if row["rule_midnight"]
                else f"Occurred at {row['tx_hour']:02d}:{row['tx_minute']:02d} during standard operating hours."
            ),
        ),
        RuleTriggerDetail(
            rule_key="duplicate",
            rule_name="Duplicate / Suspicious Pattern",
            triggered=bool(row["rule_duplicate"]),
            weight=int(weights["duplicate"]),
            contribution=float(weights["duplicate"] if row["rule_duplicate"] else 0),
            reason=(
                f"Repeated matching amount and behavioral cohort signature within {dup_win}s."
                if row["rule_duplicate"]
                else f"No rapid duplicate amount/cohort sequence within {dup_win}s."
            ),
        ),
        RuleTriggerDetail(
            rule_key="outlier",
            rule_name="Statistical Outlier",
            triggered=bool(row["rule_outlier"]),
            weight=int(weights["outlier"]),
            contribution=float(weights["outlier"] if row["rule_outlier"] else 0),
            reason=(
                f"Multi-feature robust outlier score {row['outlier_score']:.2f} exceeded IQR/Z-score fence."
                if row["rule_outlier"]
                else f"Outlier score {row['outlier_score']:.2f} falls within normal multivariate dispersion."
            ),
        ),
    ]

    return TransactionDetailResponse(
        transaction_id=row["transaction_id"],
        batch_id=row["batch_id"],
        tx_time_seconds=row["tx_time_seconds"],
        tx_timestamp_iso=row["tx_timestamp_iso"],
        tx_day=row["tx_day"],
        tx_hour=row["tx_hour"],
        tx_minute=row["tx_minute"],
        time_bucket=row["time_bucket"],
        is_midnight=row["is_midnight"],
        is_midnight_boundary=row["is_midnight_boundary"],
        amount=row["amount"],
        fraud_label=row["fraud_label"],
        fraud_flag=row["fraud_flag"],
        risk_score=row["risk_score"],
        risk_level=row["risk_level"],
        rule_high_amount=row["rule_high_amount"],
        rule_velocity=row["rule_velocity"],
        rule_midnight=row["rule_midnight"],
        rule_duplicate=row["rule_duplicate"],
        rule_outlier=row["rule_outlier"],
        velocity_tx_count=row["velocity_tx_count"],
        outlier_score=row["outlier_score"],
        is_duplicate_suspect=row["is_duplicate_suspect"],
        velocity_group_key=row["velocity_group_key"],
        triggered_rules=_split_rules(row.get("triggered_rules_text")),
        explanation_summary=row["explanation_summary"],
        rule_breakdown=breakdown,
    )
