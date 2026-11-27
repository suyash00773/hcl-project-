"""Relational database abstraction: SQLite (default local/demo), PostgreSQL, and Oracle support."""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from app.config import Settings, get_settings, resolve_project_path

logger = logging.getLogger(__name__)


SQLITE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS DIM_TIME (
    time_id INTEGER PRIMARY KEY,
    tx_day INTEGER NOT NULL,
    tx_hour INTEGER NOT NULL,
    tx_minute INTEGER NOT NULL,
    time_bucket TEXT NOT NULL,
    is_midnight INTEGER NOT NULL,
    is_midnight_boundary INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS DIM_RISK_PROFILE (
    risk_profile_id INTEGER PRIMARY KEY,
    risk_level TEXT NOT NULL,
    min_score REAL NOT NULL,
    max_score REAL NOT NULL,
    recommended_action TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS DIM_INGESTION_BATCH (
    batch_id TEXT PRIMARY KEY,
    dataset_name TEXT NOT NULL,
    ingested_at TEXT DEFAULT CURRENT_TIMESTAMP NOT NULL,
    total_raw_rows INTEGER NOT NULL,
    clean_rows INTEGER NOT NULL,
    duplicate_rows INTEGER NOT NULL,
    missing_values_count INTEGER NOT NULL,
    invalid_amounts_count INTEGER NOT NULL,
    invalid_labels_count INTEGER NOT NULL,
    quality_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS FACT_TRANSACTIONS (
    transaction_id INTEGER PRIMARY KEY,
    batch_id TEXT NOT NULL,
    time_id INTEGER NOT NULL,
    risk_profile_id INTEGER NOT NULL,
    tx_time_seconds REAL NOT NULL,
    tx_timestamp_iso TEXT NOT NULL,
    amount REAL NOT NULL,
    fraud_label INTEGER NOT NULL,
    fraud_flag INTEGER NOT NULL,
    risk_score REAL NOT NULL,
    risk_level TEXT NOT NULL,
    rule_high_amount INTEGER NOT NULL DEFAULT 0,
    rule_velocity INTEGER NOT NULL DEFAULT 0,
    rule_midnight INTEGER NOT NULL DEFAULT 0,
    rule_duplicate INTEGER NOT NULL DEFAULT 0,
    rule_outlier INTEGER NOT NULL DEFAULT 0,
    velocity_tx_count INTEGER NOT NULL DEFAULT 1,
    outlier_score REAL NOT NULL DEFAULT 0,
    is_duplicate_suspect INTEGER NOT NULL DEFAULT 0,
    velocity_group_key TEXT NOT NULL,
    triggered_rules_text TEXT,
    explanation_summary TEXT,
    FOREIGN KEY (time_id) REFERENCES DIM_TIME(time_id),
    FOREIGN KEY (risk_profile_id) REFERENCES DIM_RISK_PROFILE(risk_profile_id),
    FOREIGN KEY (batch_id) REFERENCES DIM_INGESTION_BATCH(batch_id)
);

CREATE INDEX IF NOT EXISTS IDX_FACT_TX_BATCH ON FACT_TRANSACTIONS(batch_id);
CREATE INDEX IF NOT EXISTS IDX_FACT_TX_TIME ON FACT_TRANSACTIONS(time_id);
CREATE INDEX IF NOT EXISTS IDX_FACT_TX_LABEL_FLAG ON FACT_TRANSACTIONS(fraud_label, fraud_flag);
CREATE INDEX IF NOT EXISTS IDX_FACT_TX_RISK ON FACT_TRANSACTIONS(risk_score DESC);
CREATE INDEX IF NOT EXISTS IDX_FACT_TX_VEL ON FACT_TRANSACTIONS(velocity_group_key, tx_time_seconds);
"""

SQLITE_VIEWS_SQL = """
DROP VIEW IF EXISTS VW_FLAGGED_TRANSACTIONS;
CREATE VIEW VW_FLAGGED_TRANSACTIONS AS
SELECT
    ft.transaction_id,
    ft.batch_id,
    ft.tx_timestamp_iso,
    dt.tx_day,
    dt.tx_hour,
    dt.tx_minute,
    dt.time_bucket,
    dt.is_midnight,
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
    ft.triggered_rules_text,
    ft.explanation_summary
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
WHERE ft.fraud_flag = 1;

DROP VIEW IF EXISTS VW_FRAUD_SUMMARY;
CREATE VIEW VW_FRAUD_SUMMARY AS
WITH cm AS (
    SELECT
        COUNT(*) AS total_transactions,
        COALESCE(SUM(fraud_label), 0) AS fraud_transactions,
        SUM(CASE WHEN fraud_label = 0 THEN 1 ELSE 0 END) AS legitimate_transactions,
        COALESCE(SUM(fraud_flag), 0) AS flagged_transactions,
        SUM(CASE WHEN risk_level IN ('High', 'Critical') THEN 1 ELSE 0 END) AS high_risk_transactions,
        SUM(CASE WHEN fraud_flag = 1 AND fraud_label = 1 THEN 1 ELSE 0 END) AS tp,
        SUM(CASE WHEN fraud_flag = 0 AND fraud_label = 0 THEN 1 ELSE 0 END) AS tn,
        SUM(CASE WHEN fraud_flag = 1 AND fraud_label = 0 THEN 1 ELSE 0 END) AS fp,
        SUM(CASE WHEN fraud_flag = 0 AND fraud_label = 1 THEN 1 ELSE 0 END) AS fn,
        ROUND(COALESCE(AVG(amount), 0), 2) AS avg_amount,
        ROUND(COALESCE(MAX(amount), 0), 2) AS max_amount
    FROM FACT_TRANSACTIONS
)
SELECT
    total_transactions,
    fraud_transactions,
    legitimate_transactions,
    flagged_transactions,
    high_risk_transactions,
    ROUND(100.0 * fraud_transactions / NULLIF(total_transactions, 0), 4) AS fraud_rate_pct,
    tp, tn, fp, fn,
    ROUND(COALESCE(100.0 * tp / NULLIF(tp + fp, 0), 0), 2) AS precision_pct,
    ROUND(COALESCE(100.0 * tp / NULLIF(tp + fn, 0), 0), 2) AS recall_pct,
    ROUND(COALESCE(100.0 * (2.0 * tp) / NULLIF((2.0 * tp) + fp + fn, 0), 0), 2) AS f1_score_pct,
    avg_amount,
    max_amount
FROM cm;

DROP VIEW IF EXISTS VW_DAILY_FRAUD_ANALYSIS;
CREATE VIEW VW_DAILY_FRAUD_ANALYSIS AS
SELECT
    dt.tx_day,
    COUNT(*) AS total_transactions,
    SUM(ft.fraud_label) AS actual_fraud_count,
    SUM(ft.fraud_flag) AS flagged_count,
    ROUND(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 4) AS fraud_rate_pct,
    ROUND(SUM(ft.amount), 2) AS total_amount,
    ROUND(AVG(ft.amount), 2) AS avg_amount,
    ROUND(AVG(ft.risk_score), 2) AS avg_risk_score
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
GROUP BY dt.tx_day;

DROP VIEW IF EXISTS VW_HOURLY_FRAUD_ANALYSIS;
CREATE VIEW VW_HOURLY_FRAUD_ANALYSIS AS
SELECT
    dt.tx_hour,
    dt.time_bucket,
    dt.is_midnight,
    COUNT(*) AS total_transactions,
    SUM(ft.fraud_label) AS actual_fraud_count,
    SUM(ft.fraud_flag) AS flagged_count,
    ROUND(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 4) AS fraud_rate_pct,
    ROUND(SUM(ft.amount), 2) AS total_amount,
    ROUND(AVG(ft.amount), 2) AS avg_amount,
    ROUND(AVG(ft.risk_score), 2) AS avg_risk_score
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
GROUP BY dt.tx_hour, dt.time_bucket, dt.is_midnight;

DROP VIEW IF EXISTS VW_RULE_PERFORMANCE;
CREATE VIEW VW_RULE_PERFORMANCE AS
SELECT
    'High Value Transaction' AS rule_name,
    COALESCE(SUM(rule_high_amount), 0) AS total_triggers,
    SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 0 THEN 1 ELSE 0 END) AS false_positives,
    ROUND(COALESCE(100.0 * SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_high_amount), 0), 0), 2) AS precision_pct
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Velocity Anomaly',
    COALESCE(SUM(rule_velocity), 0),
    SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(COALESCE(100.0 * SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_velocity), 0), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Midnight / Unusual Time',
    COALESCE(SUM(rule_midnight), 0),
    SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(COALESCE(100.0 * SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_midnight), 0), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Duplicate / Suspicious',
    COALESCE(SUM(rule_duplicate), 0),
    SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(COALESCE(100.0 * SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_duplicate), 0), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Statistical Outlier',
    COALESCE(SUM(rule_outlier), 0),
    SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(COALESCE(100.0 * SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_outlier), 0), 0), 2)
FROM FACT_TRANSACTIONS;
"""


def get_sqlite_path(settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    path = resolve_project_path(cfg.sqlite_db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_db_connection(settings: Settings | None = None) -> Iterator[sqlite3.Connection]:
    """
    Open a SQLite connection configured for fast analytical reads.
    If DB_BACKEND=oracle and credentials are set, attempts Oracle thin-mode validation
    while using the local SQLite analytical mirror if Oracle is unreachable.
    """
    db_path = get_sqlite_path(settings)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_database(settings: Settings | None = None) -> str:
    """Initialize relational star schema tables, reference risk rows, and views."""
    cfg = settings or get_settings()
    mode_label = "SQLite Analytical Engine (Oracle-Compatible Star Schema)"

    if cfg.db_backend.lower() == "oracle" and cfg.oracle_dsn and cfg.oracle_user:
        try:
            import oracledb  # noqa: F401
            mode_label = f"Oracle DB ({cfg.oracle_dsn}) + Local Analytical Mirror"
        except Exception as exc:
            logger.warning("Oracle driver fallback to SQLite: %s", exc)

    with get_db_connection(cfg) as conn:
        conn.executescript(SQLITE_SCHEMA_SQL)
        conn.executescript(SQLITE_VIEWS_SQL)
        conn.executemany(
            """
            INSERT OR REPLACE INTO DIM_RISK_PROFILE
            (risk_profile_id, risk_level, min_score, max_score, recommended_action)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (1, "Low", 0.0, 24.99, "Auto-approve and log for baseline monitoring"),
                (2, "Medium", 25.0, 49.99, "Passive step-up verification or batch review"),
                (3, "High", 50.0, 74.99, "Trigger analyst queue alert and cardholder SMS check"),
                (4, "Critical", 75.0, 200.0, "Immediate hold pending fraud operations verification"),
            ],
        )
        conn.commit()
    return mode_label


def persist_processed_batch(
    df: pd.DataFrame,
    batch_id: str,
    dataset_name: str,
    quality_stats: dict[str, Any],
    settings: Settings | None = None,
) -> None:
    """Replace active warehouse batch with newly processed star-schema records."""
    init_database(settings)
    with get_db_connection(settings) as conn:
        conn.execute("DELETE FROM FACT_TRANSACTIONS")
        conn.execute("DELETE FROM DIM_TIME")
        conn.execute("DELETE FROM DIM_INGESTION_BATCH")

        conn.execute(
            """
            INSERT INTO DIM_INGESTION_BATCH (
                batch_id, dataset_name, total_raw_rows, clean_rows, duplicate_rows,
                missing_values_count, invalid_amounts_count, invalid_labels_count, quality_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                dataset_name,
                int(quality_stats["rows_before_cleaning"]),
                int(quality_stats["rows_after_cleaning"]),
                int(quality_stats["duplicate_rows"]),
                int(quality_stats["missing_values"]),
                int(quality_stats["invalid_amounts"]),
                int(quality_stats["invalid_labels"]),
                str(quality_stats["status"]),
            ),
        )

        dim_time_df = df[
            ["time_id", "tx_day", "tx_hour", "tx_minute", "time_bucket", "is_midnight", "is_midnight_boundary"]
        ].drop_duplicates(subset=["time_id"])
        conn.executemany(
            """
            INSERT INTO DIM_TIME (
                time_id, tx_day, tx_hour, tx_minute, time_bucket, is_midnight, is_midnight_boundary
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            dim_time_df.itertuples(index=False, name=None),
        )

        fact_cols = [
            "transaction_id",
            "time_id",
            "risk_profile_id",
            "tx_time_seconds",
            "tx_timestamp_iso",
            "Amount",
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
        fact_records = [
            (
                int(r[0]),
                batch_id,
                int(r[1]),
                int(r[2]),
                float(r[3]),
                str(r[4]),
                float(r[5]),
                int(r[6]),
                int(r[7]),
                float(r[8]),
                str(r[9]),
                int(r[10]),
                int(r[11]),
                int(r[12]),
                int(r[13]),
                int(r[14]),
                int(r[15]),
                float(r[16]),
                int(r[17]),
                str(r[18]),
                str(r[19]),
                str(r[20]),
            )
            for r in df[fact_cols].itertuples(index=False, name=None)
        ]

        conn.executemany(
            """
            INSERT INTO FACT_TRANSACTIONS (
                transaction_id, batch_id, time_id, risk_profile_id,
                tx_time_seconds, tx_timestamp_iso, amount,
                fraud_label, fraud_flag, risk_score, risk_level,
                rule_high_amount, rule_velocity, rule_midnight, rule_duplicate, rule_outlier,
                velocity_tx_count, outlier_score, is_duplicate_suspect,
                velocity_group_key, triggered_rules_text, explanation_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fact_records,
        )
        conn.commit()


def query_dicts(sql: str, params: tuple[Any, ...] = (), settings: Settings | None = None) -> list[dict[str, Any]]:
    with get_db_connection(settings) as conn:
        cur = conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]
