-- ============================================================================
-- 04_analysis_queries.sql
-- Oracle SQL Analytical Queries for Credit Card Fraud Pattern Analysis
-- Demonstrates aggregations, CASE classification, and SQL window functions.
-- ============================================================================

-- 1. Overall Fraud Percentage & Flagged Rate
SELECT
    COUNT(*)                                                        AS total_transactions,
    SUM(fraud_label)                                                AS actual_fraud_count,
    SUM(CASE WHEN fraud_label = 0 THEN 1 ELSE 0 END)                AS legitimate_count,
    ROUND(100.0 * SUM(fraud_label) / NULLIF(COUNT(*), 0), 4)        AS fraud_percentage,
    SUM(fraud_flag)                                                 AS flagged_count,
    ROUND(100.0 * SUM(fraud_flag) / NULLIF(COUNT(*), 0), 4)         AS flagged_percentage,
    ROUND(AVG(amount), 2)                                           AS avg_amount,
    MAX(amount)                                                     AS max_amount
FROM FACT_TRANSACTIONS;

-- 2. Transaction Volume, Fraud Count, and Fraud Rate by Hour
SELECT
    dt.tx_hour,
    dt.time_bucket,
    COUNT(*)                                                        AS total_tx,
    SUM(ft.fraud_label)                                             AS fraud_tx,
    SUM(ft.fraud_flag)                                              AS flagged_tx,
    ROUND(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 3)     AS fraud_rate_pct,
    ROUND(AVG(ft.amount), 2)                                        AS avg_amount,
    SUM(ft.amount)                                                  AS total_volume
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
GROUP BY dt.tx_hour, dt.time_bucket
ORDER BY dt.tx_hour;

-- 3. SQL Window Function: Rolling Transaction Velocity Analysis (300-second RANGE window)
-- Note: Uses derived velocity_group_key because the ULB dataset omits raw card PANs for privacy.
SELECT
    transaction_id,
    velocity_group_key,
    tx_time_seconds,
    amount,
    fraud_label,
    COUNT(*) OVER (
        PARTITION BY velocity_group_key
        ORDER BY tx_time_seconds
        RANGE BETWEEN 300 PRECEDING AND CURRENT ROW
    ) AS rolling_5min_tx_count,
    SUM(amount) OVER (
        PARTITION BY velocity_group_key
        ORDER BY tx_time_seconds
        RANGE BETWEEN 300 PRECEDING AND CURRENT ROW
    ) AS rolling_5min_amount,
    tx_time_seconds - LAG(tx_time_seconds) OVER (
        PARTITION BY velocity_group_key
        ORDER BY tx_time_seconds
    ) AS seconds_since_prev_tx
FROM FACT_TRANSACTIONS
ORDER BY rolling_5min_tx_count DESC, risk_score DESC
FETCH FIRST 25 ROWS ONLY;

-- 4. Duplicate / Near-Duplicate Transaction Analysis using LAG & ROW_NUMBER
WITH ranked_signatures AS (
    SELECT
        transaction_id,
        tx_time_seconds,
        amount,
        fraud_label,
        fraud_flag,
        risk_score,
        ROW_NUMBER() OVER (
            PARTITION BY amount, velocity_group_key
            ORDER BY tx_time_seconds, transaction_id
        ) AS dup_sequence_num,
        tx_time_seconds - LAG(tx_time_seconds) OVER (
            PARTITION BY amount, velocity_group_key
            ORDER BY tx_time_seconds, transaction_id
        ) AS gap_seconds
    FROM FACT_TRANSACTIONS
)
SELECT
    transaction_id,
    amount,
    tx_time_seconds,
    dup_sequence_num,
    gap_seconds,
    fraud_label,
    fraud_flag,
    risk_score
FROM ranked_signatures
WHERE dup_sequence_num > 1 AND gap_seconds <= 120
ORDER BY gap_seconds ASC, amount DESC;

-- 5. High-Value Transaction Analysis (Comparing Flagged vs Actual Fraud across Amount Tiers)
SELECT
    CASE
        WHEN amount < 10 THEN 'Micro (< $10)'
        WHEN amount < 50 THEN 'Small ($10 - $49.99)'
        WHEN amount < 200 THEN 'Medium ($50 - $199.99)'
        WHEN amount < 500 THEN 'Elevated ($200 - $499.99)'
        ELSE 'High ($500+)'
    END AS amount_tier,
    COUNT(*)                                                        AS tx_count,
    SUM(fraud_label)                                                AS actual_fraud,
    SUM(fraud_flag)                                                 AS flagged_tx,
    ROUND(100.0 * SUM(fraud_label) / NULLIF(COUNT(*), 0), 3)        AS fraud_rate_pct,
    ROUND(AVG(risk_score), 2)                                       AS avg_risk_score
FROM FACT_TRANSACTIONS
GROUP BY
    CASE
        WHEN amount < 10 THEN 'Micro (< $10)'
        WHEN amount < 50 THEN 'Small ($10 - $49.99)'
        WHEN amount < 200 THEN 'Medium ($50 - $199.99)'
        WHEN amount < 500 THEN 'Elevated ($200 - $499.99)'
        ELSE 'High ($500+)'
    END
ORDER BY avg_risk_score DESC;

-- 6. Fraud Transactions by Risk Level
SELECT
    dr.risk_level,
    COUNT(ft.transaction_id)                                        AS total_tx,
    SUM(ft.fraud_label)                                             AS actual_fraud,
    ROUND(100.0 * SUM(ft.fraud_label) / NULLIF(COUNT(*), 0), 3)     AS precision_within_band_pct,
    ROUND(AVG(ft.amount), 2)                                        AS avg_amount,
    dr.recommended_action
FROM FACT_TRANSACTIONS ft
JOIN DIM_RISK_PROFILE dr ON ft.risk_profile_id = dr.risk_profile_id
GROUP BY dr.risk_profile_id, dr.risk_level, dr.recommended_action
ORDER BY dr.risk_profile_id;

-- 7. Rule Trigger Counts and Individual Rule Precision
SELECT
    'High Value Transaction' AS rule_name,
    SUM(rule_high_amount)    AS trigger_count,
    SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 1 THEN 1 ELSE 0 END) AS true_positives,
    ROUND(100.0 * SUM(CASE WHEN rule_high_amount = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_high_amount), 0), 2) AS rule_precision_pct
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Velocity Anomaly',
    SUM(rule_velocity),
    SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_velocity = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_velocity), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Midnight / Unusual Time',
    SUM(rule_midnight),
    SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_midnight = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_midnight), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Duplicate / Suspicious',
    SUM(rule_duplicate),
    SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_duplicate = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_duplicate), 0), 2)
FROM FACT_TRANSACTIONS
UNION ALL
SELECT
    'Statistical Outlier',
    SUM(rule_outlier),
    SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 1 THEN 1 ELSE 0 END),
    ROUND(100.0 * SUM(CASE WHEN rule_outlier = 1 AND fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(rule_outlier), 0), 2)
FROM FACT_TRANSACTIONS;

-- 8. Confusion Matrix & Precision / Recall / F1 Supporting Query
WITH cm AS (
    SELECT
        SUM(CASE WHEN fraud_flag = 1 AND fraud_label = 1 THEN 1 ELSE 0 END) AS tp,
        SUM(CASE WHEN fraud_flag = 0 AND fraud_label = 0 THEN 1 ELSE 0 END) AS tn,
        SUM(CASE WHEN fraud_flag = 1 AND fraud_label = 0 THEN 1 ELSE 0 END) AS fp,
        SUM(CASE WHEN fraud_flag = 0 AND fraud_label = 1 THEN 1 ELSE 0 END) AS fn
    FROM FACT_TRANSACTIONS
)
SELECT
    tp, tn, fp, fn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)                       AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)                       AS recall_pct,
    ROUND(100.0 * (2.0 * tp) / NULLIF((2.0 * tp) + fp + fn, 0), 2)  AS f1_score_pct,
    ROUND(100.0 * fp / NULLIF(fp + tn, 0), 4)                       AS false_positive_rate_pct
FROM cm;

-- 9. Top 20 Suspicious Transactions Ranked by Risk Score & Outlier Score
SELECT
    ft.transaction_id,
    ft.tx_timestamp_iso,
    dt.tx_hour,
    ft.amount,
    ft.risk_score,
    ft.risk_level,
    ft.fraud_flag,
    ft.fraud_label,
    ft.triggered_rules_text
FROM FACT_TRANSACTIONS ft
JOIN DIM_TIME dt ON ft.time_id = dt.time_id
ORDER BY ft.risk_score DESC, ft.outlier_score DESC, ft.amount DESC
FETCH FIRST 20 ROWS ONLY;
