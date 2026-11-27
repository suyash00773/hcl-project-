-- ============================================================================
-- 06_validation.sql
-- Post-Load Data Integrity, Referential, and Analytical Consistency Checks
-- ============================================================================

-- 1. Verify Row Counts Across Tables
SELECT 'DIM_RISK_PROFILE' AS table_name, COUNT(*) AS row_count FROM DIM_RISK_PROFILE
UNION ALL
SELECT 'DIM_INGESTION_BATCH', COUNT(*) FROM DIM_INGESTION_BATCH
UNION ALL
SELECT 'DIM_TIME', COUNT(*) FROM DIM_TIME
UNION ALL
SELECT 'FACT_TRANSACTIONS', COUNT(*) FROM FACT_TRANSACTIONS;

-- 2. Verify No Orphaned Dimension Keys (Expected: 0)
SELECT COUNT(*) AS orphan_time_keys
FROM FACT_TRANSACTIONS ft
LEFT JOIN DIM_TIME dt ON ft.time_id = dt.time_id
WHERE dt.time_id IS NULL;

SELECT COUNT(*) AS orphan_risk_keys
FROM FACT_TRANSACTIONS ft
LEFT JOIN DIM_RISK_PROFILE dr ON ft.risk_profile_id = dr.risk_profile_id
WHERE dr.risk_profile_id IS NULL;

-- 3. Verify Midnight Boundary Mapping (23:59 -> 00:00 -> 00:01)
SELECT
    tx_day,
    tx_hour,
    tx_minute,
    time_bucket,
    is_midnight,
    is_midnight_boundary
FROM DIM_TIME
WHERE (tx_hour = 23 AND tx_minute >= 55)
   OR (tx_hour = 0 AND tx_minute <= 5)
ORDER BY tx_day, tx_hour, tx_minute;

-- 4. Verify Risk Score Consistency with Risk Level Bands
SELECT
    ft.transaction_id,
    ft.risk_score,
    ft.risk_level,
    dr.min_score,
    dr.max_score
FROM FACT_TRANSACTIONS ft
JOIN DIM_RISK_PROFILE dr ON ft.risk_profile_id = dr.risk_profile_id
WHERE ft.risk_score < dr.min_score OR ft.risk_score > dr.max_score;

-- 5. Verify Views Return Results Without Errors
SELECT * FROM VW_FRAUD_SUMMARY;
SELECT * FROM VW_RULE_PERFORMANCE;
SELECT * FROM VW_HOURLY_FRAUD_ANALYSIS ORDER BY tx_hour;
