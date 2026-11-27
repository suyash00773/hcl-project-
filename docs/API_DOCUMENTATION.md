# API Documentation

Base URL (local): `http://localhost:8000`
Interactive OpenAPI Docs: `http://localhost:8000/docs`

---

## Endpoints

### `GET /api/health`
Returns service status, active dataset name, and database backend mode.

### `POST /api/upload`
Uploads a `.csv` file (`multipart/form-data`, field `file`), runs schema validation, cleaning, feature engineering, 5-rule fraud scoring, evaluation, SQL persistence, and Power BI export generation.
- **400 Bad Request**: Empty CSV, non-CSV extension, malformed CSV, or missing required columns (`Time`, `Amount`, `Class`).

### `POST /api/process`
Re-runs the pipeline on either `demo` or `uploaded` dataset with custom rule weights, flag score threshold, midnight hour bounds, and velocity parameters.
```json
{
  "source": "demo",
  "weights": {
    "high_amount": 25,
    "velocity": 30,
    "midnight": 15,
    "duplicate": 20,
    "outlier": 20
  },
  "flag_threshold_score": 45,
  "midnight_start_hour": 0,
  "midnight_end_hour": 5,
  "velocity_window_seconds": 300,
  "velocity_min_count": 4
}
```

### `GET /api/summary`
Returns executive KPIs, confusion matrix metrics, active thresholds, and 6 dynamic analytical insights.

### `GET /api/transactions`
Returns paginated, filtered, and sorted transactions.
- Query params: `fraud_label` (`0|1`), `fraud_flag` (`0|1`), `risk_level` (`Low|Medium|High|Critical`), `min_amount`, `max_amount`, `hour` (`0..23`), `rule` (`high_amount|velocity|midnight|duplicate|outlier`), `search`, `sort_by`, `sort_dir` (`asc|desc`), `page`, `page_size`.

### `GET /api/transactions/{id}`
Returns full transaction details, human-readable explanation summary, and per-rule attribution breakdown.

### `GET /api/fraud-patterns`
Returns aggregated distributions (`fraud_by_hour`, `fraud_by_amount_range`, `fraud_by_time_bucket`, `risk_distribution`, `rule_frequency`, `duplicate_analysis`, `outlier_analysis`). Supports `risk_level`, `time_bucket`, `only_flagged`.

### `GET /api/rule-performance`
Returns confusion matrix metrics and `VW_RULE_PERFORMANCE` SQL view statistics.

### `GET /api/data-quality`
Returns pre/post-cleaning row counts, anomaly counts, `PASS`/`WARNING`/`FAIL` status, and cleaning audit operations.

### `GET /api/metrics`
Returns precision, recall, F1-score, accuracy, specificity, and false positive rate.

### `GET /api/sql-analytics`
Executes live SQL views (`VW_FRAUD_SUMMARY`, `VW_HOURLY_FRAUD_ANALYSIS`, `VW_RULE_PERFORMANCE`) and SQL window-function velocity anomaly queries.

### `GET /api/export?format=cleaned|powerbi`
Downloads `cleaned_transactions.csv` or `powerbi_export.csv`.
