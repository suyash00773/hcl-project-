-- ============================================================================
-- 05_views.sql
-- Oracle Analytical Views Consumed by Reporting & BI Tools (Power BI / FastAPI)
-- ============================================================================

-- 1. Flagged Transactions View
CREATE OR REPLACE VIEW VW_FLAGGED_TRANSACTIONS AS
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

-- 2. Executive Fraud Summary View
CREATE OR REPLACE VIEW VW_FRAUD_SUMMARY AS
WITH cm AS (
    SELECT
        COUNT(*)                                                            AS total_transactions,
        SUM(fraud_label)                                                    AS fraud_transactions,
        SUM(CASE WHEN fraud_label = 0 THEN 1 ELSE 0 END)                    AS legitimate_transactions,
        SUM(fraud_flag)                                                     AS flagged_transactions,
        SUM(CASE WHEN risk_level IN ('High', 'Critical') THEN 1 ELSE 0 END) AS high_risk_transactions,
        SUM(CASE WHEN fraud_flag = 1 AND fraud_label = 1 THEN 1 ELSE 0 END) AS tp,
        SUM(CASE WHEN fraud_flag = 0 AND fraud_label = 0 THEN 1 ELSE 0 END) AS tn,
        SUM(CASE WHEN fraud_flag = 1 AND fraud_label = 0 THEN 1 ELSE 0 END) AS fp,
        SUM(CASE WHEN fraud_flag = 0 AND fraud_label = 1 THEN 1 ELSE 0 END) AS fn,
        ROUND(AVG(amount), 2)                                               AS avg_amount,
        MAX(amount)                                                         AS max_amount
    FROM FACT_TRANSACTIONS
)
SELECT
    total_transactions,
    fraud_transactions,
    legitimate_transactions,
    flagged_transactions,
    high_risk_transactions,
    ROUND(100.0 * fraud_transactions / NULLIF(total_transactions, 0), 4)    AS fraud_rate_pct,
    tp, tn, fp, fn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)                               AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)                               AS recall_pct,
    ROUND(100.0 * (2.0 * tp) / NULLIF((2.0 * tp) + fp + fn, 0), 2)          AS f1_score_pct,
    avg_amount,
    max_amount
FROM cm;

-- 3. Daily Fraud Analysis View
CREATE OR REPLACE VIEW VW_DAILY_FRAUD_ANALYSIS AS
SELECT
    dt.tx_day,
    COUNT(*)                                                                AS total_transactions,
    SUM(ft.fraud_label)                                                     AS actual_fraud_count,
    SUM(ft.fraud_flag)                                                      AS flagged_count,
    ROUND(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 4)             AS fraud_rate_pct,
    ROUND(SUM(ft.amount), 2)                                                AS total_amount,
    ROUND(AVG(ft.amount), 2)                                                AS avg_amount,
    ROUND(AVG(ft.risk_score), 2)                                            AS avg_risk_score
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
GROUP BY dt.tx_day;

-- 4. Hourly Fraud Analysis View
CREATE OR REPLACE VIEW VW_HOURLY_FRAUD_ANALYSIS AS
SELECT
    dt.tx_hour,
    dt.time_bucket,
    dt.is_midnight,
    COUNT(*)                                                                AS total_transactions,
    SUM(ft.fraud_label)                                                     AS actual_fraud_count,
    SUM(ft.fraud_flag)                                                      AS flagged_count,
    ROUND(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 4)             AS fraud_rate_pct,
    ROUND(SUM(ft.amount), 2)                                                AS total_amount,
    ROUND(AVG(ft.amount), 2)                                                AS avg_amount,
    ROUND(AVG(ft.risk_score), 2)                                            AS avg_risk_score
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
GROUP BY dt.tx_hour, dt.time_bucket, dt.is_midnight;

-- 5. Rule Performance View
CREATE OR REPLACE VIEW VW_RULE_PERFORMANCE AS
SELECT
    'High Value Transaction' AS rule_name,
    SUM(rule_high_amount)    AS total_triggers,
    SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 0 THEN 1 ELSE 0 END) AS false_positives,
    ROUND(100.0 * SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_high_amount), 0), 2) AS precision_pct
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Velocity Anomaly',
    SUM(rule_velocity),
    SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_velocity), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Midnight / Unusual Time',
    SUM(rule_midnight),
    SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_midnight), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Duplicate / Suspicious',
    SUM(rule_duplicate),
    SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_duplicate), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Statistical Outlier',
    SUM(rule_outlier),
    SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 0 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_outlier), 0), 2)
FROM FACT_TRANSACTIONS;
