# Database Star Schema & ER Diagram

```mermaid
erDiagram
    DIM_INGESTION_BATCH ||--o{ FACT_TRANSACTIONS : "tracks ingestion of"
    DIM_TIME ||--o{ FACT_TRANSACTIONS : "categorizes timestamp of"
    DIM_RISK_PROFILE ||--o{ FACT_TRANSACTIONS : "classifies risk band of"

    DIM_INGESTION_BATCH {
        varchar batch_id PK
        varchar dataset_name
        timestamp ingested_at
        number total_raw_rows
        number clean_rows
        number duplicate_rows
        number missing_values_count
        number invalid_amounts_count
        number invalid_labels_count
        varchar quality_status
    }

    DIM_TIME {
        number time_id PK
        number tx_day
        number tx_hour
        number tx_minute
        varchar time_bucket
        number is_midnight
        number is_midnight_boundary
    }

    DIM_RISK_PROFILE {
        number risk_profile_id PK
        varchar risk_level
        number min_score
        number max_score
        varchar recommended_action
    }

    FACT_TRANSACTIONS {
        number transaction_id PK
        varchar batch_id FK
        number time_id FK
        number risk_profile_id FK
        number tx_time_seconds
        varchar tx_timestamp_iso
        number amount
        number fraud_label
        number fraud_flag
        number risk_score
        varchar risk_level
        number rule_high_amount
        number rule_velocity
        number rule_midnight
        number rule_duplicate
        number rule_outlier
        number velocity_tx_count
        number outlier_score
        number is_duplicate_suspect
        varchar velocity_group_key
        varchar triggered_rules_text
        varchar explanation_summary
    }
```
