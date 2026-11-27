-- ============================================================================
-- 03_insert_sample_data.sql
-- Oracle Seed & Sample Loading Script
-- Populates reference dimensions and representative sample transactions.
-- For bulk loading cleaned_transactions.csv, use SQL*Loader or Python oracledb.
-- ============================================================================

-- 1. Populate Risk Profile Dimension
INSERT INTO DIM_RISK_PROFILE (risk_profile_id, risk_level, min_score, max_score, recommended_action)
VALUES (1, 'Low', 0, 24.99, 'Auto-approve and log for baseline monitoring');

INSERT INTO DIM_RISK_PROFILE (risk_profile_id, risk_level, min_score, max_score, recommended_action)
VALUES (2, 'Medium', 25, 49.99, 'Passive step-up verification or batch review');

INSERT INTO DIM_RISK_PROFILE (risk_profile_id, risk_level, min_score, max_score, recommended_action)
VALUES (3, 'High', 50, 74.99, 'Trigger analyst queue alert and cardholder SMS check');

INSERT INTO DIM_RISK_PROFILE (risk_profile_id, risk_level, min_score, max_score, recommended_action)
VALUES (4, 'Critical', 75, 150.00, 'Immediate hold pending fraud operations verification');

-- 2. Populate Sample Ingestion Batch
INSERT INTO DIM_INGESTION_BATCH (
    batch_id, dataset_name, total_raw_rows, clean_rows, duplicate_rows,
    missing_values_count, invalid_amounts_count, invalid_labels_count, quality_status
) VALUES (
    'sample-batch-001', 'ULB Credit Card Sample', 6, 6, 1, 0, 0, 0, 'PASS'
);

-- 3. Populate Sample Time Dimension Records (including 23:59 -> 00:00 -> 00:01 boundary)
INSERT INTO DIM_TIME (time_id, tx_day, tx_hour, tx_minute, time_bucket, is_midnight, is_midnight_boundary)
VALUES (1439, 0, 23, 59, 'Evening (18-23)', 0, 1);

INSERT INTO DIM_TIME (time_id, tx_day, tx_hour, tx_minute, time_bucket, is_midnight, is_midnight_boundary)
VALUES (1440, 1, 0, 0, 'Late Night (00-05)', 1, 1);

INSERT INTO DIM_TIME (time_id, tx_day, tx_hour, tx_minute, time_bucket, is_midnight, is_midnight_boundary)
VALUES (1441, 1, 0, 1, 'Late Night (00-05)', 1, 1);

INSERT INTO DIM_TIME (time_id, tx_day, tx_hour, tx_minute, time_bucket, is_midnight, is_midnight_boundary)
VALUES (1560, 1, 2, 0, 'Late Night (00-05)', 1, 0);

INSERT INTO DIM_TIME (time_id, tx_day, tx_hour, tx_minute, time_bucket, is_midnight, is_midnight_boundary)
VALUES (2160, 1, 12, 0, 'Afternoon (12-17)', 0, 0);

-- 4. Populate Sample Fact Transactions
INSERT INTO FACT_TRANSACTIONS (
    transaction_id, batch_id, time_id, risk_profile_id, tx_time_seconds, tx_timestamp_iso,
    amount, fraud_label, fraud_flag, risk_score, risk_level,
    rule_high_amount, rule_velocity, rule_midnight, rule_duplicate, rule_outlier,
    velocity_tx_count, outlier_score, is_duplicate_suspect, velocity_group_key,
    triggered_rules_text, explanation_summary
) VALUES (
    1, 'sample-batch-001', 1439, 1, 86340, '2023-09-01T23:59:00',
    42.50, 0, 0, 0, 'Low',
    0, 0, 0, 0, 0,
    1, 0.4200, 0, 'AMT_25_50|PCA_0',
    'None', 'Normal transaction within baseline amount and time thresholds.'
);

INSERT INTO FACT_TRANSACTIONS (
    transaction_id, batch_id, time_id, risk_profile_id, tx_time_seconds, tx_timestamp_iso,
    amount, fraud_label, fraud_flag, risk_score, risk_level,
    rule_high_amount, rule_velocity, rule_midnight, rule_duplicate, rule_outlier,
    velocity_tx_count, outlier_score, is_duplicate_suspect, velocity_group_key,
    triggered_rules_text, explanation_summary
) VALUES (
    2, 'sample-batch-001', 1440, 3, 86400, '2023-09-02T00:00:00',
    1290.00, 1, 1, 60, 'High',
    1, 0, 1, 0, 1,
    1, 5.1800, 0, 'AMT_1000P|PCA_2',
    'High Value Transaction, Midnight / Unusual Time, Statistical Outlier',
    'Flagged due to high amount above 95th percentile/IQR fence, midnight hour (00:00), and multi-component PCA outlier.'
);

INSERT INTO FACT_TRANSACTIONS (
    transaction_id, batch_id, time_id, risk_profile_id, tx_time_seconds, tx_timestamp_iso,
    amount, fraud_label, fraud_flag, risk_score, risk_level,
    rule_high_amount, rule_velocity, rule_midnight, rule_duplicate, rule_outlier,
    velocity_tx_count, outlier_score, is_duplicate_suspect, velocity_group_key,
    triggered_rules_text, explanation_summary
) VALUES (
    3, 'sample-batch-001', 1441, 2, 86460, '2023-09-02T00:01:00',
    19.99, 0, 0, 35, 'Medium',
    0, 0, 1, 1, 0,
    2, 0.8500, 1, 'AMT_0_25|PCA_1',
    'Midnight / Unusual Time, Duplicate / Suspicious Pattern',
    'Occurred during midnight window (00:01) with near-identical repeated amount/signature.'
);

INSERT INTO FACT_TRANSACTIONS (
    transaction_id, batch_id, time_id, risk_profile_id, tx_time_seconds, tx_timestamp_iso,
    amount, fraud_label, fraud_flag, risk_score, risk_level,
    rule_high_amount, rule_velocity, rule_midnight, rule_duplicate, rule_outlier,
    velocity_tx_count, outlier_score, is_duplicate_suspect, velocity_group_key,
    triggered_rules_text, explanation_summary
) VALUES (
    4, 'sample-batch-001', 1560, 4, 93600, '2023-09-02T02:00:00',
    2125.87, 1, 1, 90, 'Critical',
    1, 1, 1, 0, 1,
    5, 7.6400, 0, 'AMT_1000P|PCA_3',
    'High Value Transaction, Velocity Anomaly, Midnight / Unusual Time, Statistical Outlier',
    'Critical risk: high amount, 5 transactions within 300s velocity cohort, 02:00 AM window, and strong PCA outlier.'
);

INSERT INTO FACT_TRANSACTIONS (
    transaction_id, batch_id, time_id, risk_profile_id, tx_time_seconds, tx_timestamp_iso,
    amount, fraud_label, fraud_flag, risk_score, risk_level,
    rule_high_amount, rule_velocity, rule_midnight, rule_duplicate, rule_outlier,
    velocity_tx_count, outlier_score, is_duplicate_suspect, velocity_group_key,
    triggered_rules_text, explanation_summary
) VALUES (
    5, 'sample-batch-001', 2160, 1, 129600, '2023-09-02T12:00:00',
    68.40, 0, 0, 0, 'Low',
    0, 0, 0, 0, 0,
    1, 0.5100, 0, 'AMT_50_100|PCA_0',
    'None', 'Normal daytime transaction.'
);

COMMIT;
