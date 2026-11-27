-- ============================================================================
-- 01_create_tables.sql
-- Oracle Database DDL: Star Schema for Credit Card Fraud Pattern Analysis
-- Compatible with Oracle 19c / 21c / 23c
-- ============================================================================

-- Drop existing objects cleanly if re-running (Oracle 23c IF EXISTS or PL/SQL block)
BEGIN
    EXECUTE IMMEDIATE 'DROP VIEW VW_RULE_PERFORMANCE';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP VIEW VW_HOURLY_FRAUD_ANALYSIS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP VIEW VW_DAILY_FRAUD_ANALYSIS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP VIEW VW_FRAUD_SUMMARY';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP VIEW VW_FLAGGED_TRANSACTIONS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE FACT_TRANSACTIONS CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_TIME CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_RISK_PROFILE CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_INGESTION_BATCH CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/

-- ----------------------------------------------------------------------------
-- Dimension Table: DIM_TIME
-- Stores discrete minute-level time buckets and midnight boundary flags
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_TIME (
    time_id               NUMBER(10)    NOT NULL,
    tx_day                NUMBER(5)     NOT NULL,
    tx_hour               NUMBER(2)     NOT NULL,
    tx_minute             NUMBER(2)     NOT NULL,
    time_bucket           VARCHAR2(30)  NOT NULL,
    is_midnight           NUMBER(1)     NOT NULL,
    is_midnight_boundary  NUMBER(1)     NOT NULL
);

-- ----------------------------------------------------------------------------
-- Dimension Table: DIM_RISK_PROFILE
-- Stores risk classification bands and recommended analyst action
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_RISK_PROFILE (
    risk_profile_id       NUMBER(4)     NOT NULL,
    risk_level            VARCHAR2(20)  NOT NULL,
    min_score             NUMBER(6,2)   NOT NULL,
    max_score             NUMBER(6,2)   NOT NULL,
    recommended_action    VARCHAR2(120) NOT NULL
);

-- ----------------------------------------------------------------------------
-- Dimension Table: DIM_INGESTION_BATCH
-- Tracks dataset uploads, data quality metrics, and pipeline runs
-- ----------------------------------------------------------------------------
CREATE TABLE DIM_INGESTION_BATCH (
    batch_id              VARCHAR2(64)  NOT NULL,
    dataset_name          VARCHAR2(150) NOT NULL,
    ingested_at           TIMESTAMP     DEFAULT CURRENT_TIMESTAMP NOT NULL,
    total_raw_rows        NUMBER(12)    NOT NULL,
    clean_rows            NUMBER(12)    NOT NULL,
    duplicate_rows        NUMBER(12)    NOT NULL,
    missing_values_count  NUMBER(12)    NOT NULL,
    invalid_amounts_count NUMBER(12)    NOT NULL,
    invalid_labels_count  NUMBER(12)    NOT NULL,
    quality_status        VARCHAR2(20)  NOT NULL
);

-- ----------------------------------------------------------------------------
-- Fact Table: FACT_TRANSACTIONS
-- Stores cleaned transactions, derived features, rule triggers, and risk score
-- ----------------------------------------------------------------------------
CREATE TABLE FACT_TRANSACTIONS (
    transaction_id        NUMBER(12)    NOT NULL,
    batch_id              VARCHAR2(64)  NOT NULL,
    time_id               NUMBER(10)    NOT NULL,
    risk_profile_id       NUMBER(4)     NOT NULL,
    tx_time_seconds       NUMBER(14,2)  NOT NULL,
    tx_timestamp_iso      VARCHAR2(32)  NOT NULL,
    amount                NUMBER(14,2)  NOT NULL,
    fraud_label           NUMBER(1)     NOT NULL,
    fraud_flag            NUMBER(1)     NOT NULL,
    risk_score            NUMBER(6,2)   NOT NULL,
    risk_level            VARCHAR2(20)  NOT NULL,
    rule_high_amount      NUMBER(1)     DEFAULT 0 NOT NULL,
    rule_velocity         NUMBER(1)     DEFAULT 0 NOT NULL,
    rule_midnight         NUMBER(1)     DEFAULT 0 NOT NULL,
    rule_duplicate        NUMBER(1)     DEFAULT 0 NOT NULL,
    rule_outlier          NUMBER(1)     DEFAULT 0 NOT NULL,
    velocity_tx_count     NUMBER(8)     DEFAULT 1 NOT NULL,
    outlier_score         NUMBER(10,4)  DEFAULT 0 NOT NULL,
    is_duplicate_suspect  NUMBER(1)     DEFAULT 0 NOT NULL,
    velocity_group_key    VARCHAR2(64)  NOT NULL,
    triggered_rules_text  VARCHAR2(500),
    explanation_summary   VARCHAR2(1000)
);
