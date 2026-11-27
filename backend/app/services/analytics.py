"""Analytical query execution against SQL views and window functions."""

from __future__ import annotations

from typing import Any

from app.config import Settings
from app.database import query_dicts


def get_fraud_patterns_analytics(
    risk_level: str | None = None,
    time_bucket: str | None = None,
    only_flagged: bool = False,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Compute filtered fraud pattern distributions from relational database."""
    where_clauses: list[str] = []
    params: list[Any] = []

    if risk_level and risk_level != "All":
        where_clauses.append("ft.risk_level = ?")
        params.append(risk_level)
    if time_bucket and time_bucket != "All":
        where_clauses.append("dt.time_bucket = ?")
        params.append(time_bucket)
    if only_flagged:
        where_clauses.append("ft.fraud_flag = 1")

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    p_tuple = tuple(params)

    fraud_by_hour = query_dicts(
        f"""
        SELECT
            dt.tx_hour AS hour,
            dt.time_bucket,
            COUNT(*) AS total_transactions,
            SUM(ft.fraud_label) AS fraud_count,
            SUM(ft.fraud_flag) AS flagged_count,
            ROUND(COALESCE(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 0), 3) AS fraud_rate_pct,
            ROUND(AVG(ft.amount), 2) AS avg_amount
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        GROUP BY dt.tx_hour, dt.time_bucket
        ORDER BY dt.tx_hour
        """,
        p_tuple,
        settings=settings,
    )

    fraud_by_amount_range = query_dicts(
        f"""
        SELECT
            CASE
                WHEN ft.amount < 10 THEN 'Micro (<$10)'
                WHEN ft.amount < 50 THEN 'Small ($10-$49.99)'
                WHEN ft.amount < 200 THEN 'Medium ($50-$199.99)'
                WHEN ft.amount < 500 THEN 'Elevated ($200-$499.99)'
                ELSE 'High ($500+)'
            END AS amount_range,
            COUNT(*) AS total_transactions,
            SUM(ft.fraud_label) AS fraud_count,
            SUM(ft.fraud_flag) AS flagged_count,
            ROUND(COALESCE(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 0), 3) AS fraud_rate_pct,
            ROUND(AVG(ft.risk_score), 2) AS avg_risk_score
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        GROUP BY amount_range
        ORDER BY MIN(ft.amount)
        """,
        p_tuple,
        settings=settings,
    )

    fraud_by_time_bucket = query_dicts(
        f"""
        SELECT
            dt.time_bucket,
            COUNT(*) AS total_transactions,
            SUM(ft.fraud_label) AS fraud_count,
            SUM(ft.fraud_flag) AS flagged_count,
            ROUND(COALESCE(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 0), 3) AS fraud_rate_pct
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        GROUP BY dt.time_bucket
        ORDER BY MIN(dt.tx_hour)
        """,
        p_tuple,
        settings=settings,
    )

    risk_distribution = query_dicts(
        f"""
        SELECT
            ft.risk_level,
            COUNT(*) AS total_transactions,
            SUM(ft.fraud_label) AS fraud_count,
            SUM(ft.fraud_flag) AS flagged_count,
            ROUND(AVG(ft.amount), 2) AS avg_amount
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        GROUP BY ft.risk_level
        ORDER BY CASE ft.risk_level
            WHEN 'Low' THEN 1
            WHEN 'Medium' THEN 2
            WHEN 'High' THEN 3
            ELSE 4 END
        """,
        p_tuple,
        settings=settings,
    )

    rule_frequency = query_dicts(
        f"""
        SELECT 'High Value Transaction' AS rule_name, COALESCE(SUM(ft.rule_high_amount), 0) AS trigger_count,
               SUM(CASE WHEN ft.rule_high_amount = 1 AND ft.fraud_label = 1 THEN 1 ELSE 0 END) AS true_positives
        FROM FACT_TRANSACTIONS ft JOIN DIM_TIME dt ON ft.time_id = dt.time_id {where_sql}
        UNION ALL
        SELECT 'Velocity Anomaly', COALESCE(SUM(ft.rule_velocity), 0),
               SUM(CASE WHEN ft.rule_velocity = 1 AND ft.fraud_label = 1 THEN 1 ELSE 0 END)
        FROM FACT_TRANSACTIONS ft JOIN DIM_TIME dt ON ft.time_id = dt.time_id {where_sql}
        UNION ALL
        SELECT 'Midnight / Unusual Time', COALESCE(SUM(ft.rule_midnight), 0),
               SUM(CASE WHEN ft.rule_midnight = 1 AND ft.fraud_label = 1 THEN 1 ELSE 0 END)
        FROM FACT_TRANSACTIONS ft JOIN DIM_TIME dt ON ft.time_id = dt.time_id {where_sql}
        UNION ALL
        SELECT 'Duplicate / Suspicious', COALESCE(SUM(ft.rule_duplicate), 0),
               SUM(CASE WHEN ft.rule_duplicate = 1 AND ft.fraud_label = 1 THEN 1 ELSE 0 END)
        FROM FACT_TRANSACTIONS ft JOIN DIM_TIME dt ON ft.time_id = dt.time_id {where_sql}
        UNION ALL
        SELECT 'Statistical Outlier', COALESCE(SUM(ft.rule_outlier), 0),
               SUM(CASE WHEN ft.rule_outlier = 1 AND ft.fraud_label = 1 THEN 1 ELSE 0 END)
        FROM FACT_TRANSACTIONS ft JOIN DIM_TIME dt ON ft.time_id = dt.time_id {where_sql}
        """,
        p_tuple * 5,
        settings=settings,
    )

    duplicate_summary = query_dicts(
        f"""
        SELECT
            CASE WHEN ft.is_duplicate_suspect = 1 THEN 'Duplicate / Suspicious' ELSE 'Unique Pattern' END AS category,
            COUNT(*) AS total_transactions,
            SUM(ft.fraud_label) AS fraud_count,
            SUM(ft.fraud_flag) AS flagged_count,
            ROUND(AVG(ft.amount), 2) AS avg_amount
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        GROUP BY ft.is_duplicate_suspect
        """,
        p_tuple,
        settings=settings,
    )

    outlier_summary = query_dicts(
        f"""
        SELECT
            CASE
                WHEN ft.outlier_score < 1.5 THEN 'Normal (<1.5)'
                WHEN ft.outlier_score < 3.5 THEN 'Moderate (1.5-3.49)'
                WHEN ft.outlier_score < 6.0 THEN 'Elevated (3.5-5.99)'
                ELSE 'Extreme (6.0+)'
            END AS outlier_band,
            COUNT(*) AS total_transactions,
            SUM(ft.fraud_label) AS fraud_count,
            SUM(ft.fraud_flag) AS flagged_count
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        {where_sql}
        GROUP BY outlier_band
        ORDER BY MIN(ft.outlier_score)
        """,
        p_tuple,
        settings=settings,
    )

    return {
        "fraud_by_hour": fraud_by_hour,
        "fraud_by_amount_range": fraud_by_amount_range,
        "fraud_by_time_bucket": fraud_by_time_bucket,
        "risk_distribution": risk_distribution,
        "rule_frequency": rule_frequency,
        "duplicate_analysis": duplicate_summary,
        "outlier_analysis": outlier_summary,
    }


def get_sql_analytics_bundle(settings: Settings | None = None) -> dict[str, Any]:
    """Execute live SQL views and SQL window-function queries against the relational store."""
    hourly_stats = query_dicts(
        "SELECT * FROM VW_HOURLY_FRAUD_ANALYSIS ORDER BY tx_hour",
        settings=settings,
    )
    rule_performance = query_dicts(
        "SELECT * FROM VW_RULE_PERFORMANCE ORDER BY total_triggers DESC",
        settings=settings,
    )
    fraud_summary_view = query_dicts(
        "SELECT * FROM VW_FRAUD_SUMMARY",
        settings=settings,
    )
    velocity_anomalies = query_dicts(
        """
        WITH windowed AS (
            SELECT
                transaction_id,
                velocity_group_key,
                tx_timestamp_iso,
                tx_time_seconds,
                amount,
                fraud_label,
                fraud_flag,
                risk_score,
                COUNT(*) OVER (
                    PARTITION BY velocity_group_key
                    ORDER BY tx_time_seconds
                    RANGE BETWEEN 300 PRECEDING AND CURRENT ROW
                ) AS rolling_5min_tx_count,
                ROUND(SUM(amount) OVER (
                    PARTITION BY velocity_group_key
                    ORDER BY tx_time_seconds
                    RANGE BETWEEN 300 PRECEDING AND CURRENT ROW
                ), 2) AS rolling_5min_amount,
                ROUND(tx_time_seconds - LAG(tx_time_seconds) OVER (
                    PARTITION BY velocity_group_key
                    ORDER BY tx_time_seconds
                ), 2) AS seconds_since_prev_tx
            FROM FACT_TRANSACTIONS
        )
        SELECT *
        FROM windowed
        WHERE rolling_5min_tx_count >= 4
        ORDER BY rolling_5min_tx_count DESC, risk_score DESC, amount DESC
        LIMIT 20
        """,
        settings=settings,
    )
    top_suspicious = query_dicts(
        """
        SELECT
            ft.transaction_id,
            ft.tx_timestamp_iso,
            dt.tx_hour,
            ft.amount,
            ft.risk_score,
            ft.risk_level,
            ft.fraud_flag,
            ft.fraud_label,
            ft.outlier_score,
            ft.velocity_tx_count,
            ft.triggered_rules_text
        FROM FACT_TRANSACTIONS ft
        JOIN DIM_TIME dt ON ft.time_id = dt.time_id
        ORDER BY ft.risk_score DESC, ft.outlier_score DESC, ft.amount DESC
        LIMIT 20
        """,
        settings=settings,
    )

    return {
        "execution_mode": "Live Relational SQL (SQLite Window Functions + Oracle-Compatible Views)",
        "fraud_summary_view": fraud_summary_view[0] if fraud_summary_view else {},
        "hourly_fraud_stats": hourly_stats,
        "rule_trigger_counts": rule_performance,
        "velocity_anomalies": velocity_anomalies,
        "top_suspicious_transactions": top_suspicious,
    }
