# Power BI Analytical Export & Dashboard Specification

## 1. Generated Dataset Export
Whenever the pipeline processes the demo dataset or an uploaded CSV, the backend generates:
- `powerbi/powerbi_export.csv` (also downloadable via `GET /api/export?format=powerbi` or from the **Data Quality** dashboard page).

### Export Schema Columns
| Column | Description |
|---|---|
| `transaction_id` | Sequential primary key |
| `tx_timestamp_iso` | ISO-8601 timestamp (`YYYY-MM-DDTHH:MM:SS`) |
| `tx_day`, `tx_hour`, `tx_minute` | Discrete time fields with exact midnight wrapping |
| `time_bucket` | `Late Night (00-05)`, `Morning (06-11)`, `Afternoon (12-17)`, `Evening (18-23)` |
| `is_midnight`, `is_midnight_boundary` | `1` for late-night window / `23:55–00:05` boundary |
| `Amount`, `amount_tier` | Transaction amount in USD and spending bucket |
| `fraud_label`, `actual_status` | Ground truth (`0`/`1`, `Legitimate`/`Fraud`) |
| `fraud_flag`, `predicted_status` | Rule-engine decision (`0`/`1`, `Not Flagged`/`Flagged`) |
| `confusion_outcome` | `True Positive`, `True Negative`, `False Positive`, `False Negative` |
| `risk_score`, `risk_level` | Composite risk score & band (`Low`, `Medium`, `High`, `Critical`) |
| `rule_high_amount`, `rule_velocity`, `rule_midnight`, `rule_duplicate`, `rule_outlier` | Binary rule flags |
| `velocity_tx_count`, `outlier_score`, `is_duplicate_suspect` | Supporting statistical & window metrics |
| `triggered_rules_text`, `explanation_summary` | Human-readable attribution |

---

## 2. How to Connect Power BI Desktop

### Option A: Connect to `powerbi_export.csv` (Recommended for Local Demo)
1. Open **Power BI Desktop** -> **Home** -> **Get data** -> **Text/CSV**.
2. Browse to `credit-card-fraud-analysis/powerbi/powerbi_export.csv`.
3. Click **Transform Data** to verify column types (`Amount` = Decimal Number, `tx_timestamp_iso` = Date/Time, `fraud_label`/`fraud_flag` = Whole Number).
4. Click **Close & Apply**.

### Option B: Connect Directly to Oracle Database
1. Run `database/01_create_tables.sql` through `database/05_views.sql` on your Oracle instance.
2. In Power BI Desktop: **Get data** -> **Database** -> **Oracle database**.
3. Enter your Oracle Server/DSN (`host:1521/XEPDB1`) and import `VW_FRAUD_SUMMARY`, `VW_HOURLY_FRAUD_ANALYSIS`, `VW_RULE_PERFORMANCE`, and `VW_FLAGGED_TRANSACTIONS`.

---

## 3. Recommended DAX Measures

```dax
Total Transactions = COUNTROWS('powerbi_export')

Fraud Transactions = CALCULATE(COUNTROWS('powerbi_export'), 'powerbi_export'[fraud_label] = 1)

Flagged Transactions = CALCULATE(COUNTROWS('powerbi_export'), 'powerbi_export'[fraud_flag] = 1)

Fraud Rate % = DIVIDE([Fraud Transactions], [Total Transactions], 0)

True Positives = CALCULATE(COUNTROWS('powerbi_export'), 'powerbi_export'[confusion_outcome] = "True Positive")

False Positives = CALCULATE(COUNTROWS('powerbi_export'), 'powerbi_export'[confusion_outcome] = "False Positive")

False Negatives = CALCULATE(COUNTROWS('powerbi_export'), 'powerbi_export'[confusion_outcome] = "False Negative")

Precision % = DIVIDE([True Positives], [True Positives] + [False Positives], 0)

Recall % = DIVIDE([True Positives], [True Positives] + [False Negatives], 0)

F1 Score % =
VAR P = [Precision %]
VAR R = [Recall %]
RETURN DIVIDE(2 * P * R, P + R, 0)
```

---

## 4. Dashboard Page Layout Specification

### Top KPI Cards Row
1. **Total Transactions**
2. **Fraud Transactions**
3. **Flagged Transactions**
4. **Fraud Rate %**
5. **Precision %**
6. **Recall %**
7. **F1 Score %**

### Visuals Grid
1. **Fraud by Hour (Line & Clustered Column Chart):** X-axis = `tx_hour`, Bars = `Total Transactions`, Line = `Fraud Transactions` / `Flagged Transactions`.
2. **Fraud by Amount Tier (Stacked Bar Chart):** Axis = `amount_tier`, Values = `Fraud Transactions`, `Flagged Transactions`.
3. **Fraud vs Legitimate (Donut Chart):** Legend = `actual_status`, Values = `Total Transactions`.
4. **Risk Level Distribution (Column Chart):** Axis = `risk_level`, Values = `Total Transactions`, Tooltip = `Fraud Transactions`.
5. **Rule Performance Matrix (Table):** Unpivoted rule columns showing Triggers, True Positives, and Precision %.
6. **Fraud Trend Over Time (Area/Line Chart):** Axis = `tx_timestamp_iso` (hourly hierarchy), Values = `Fraud Transactions` and `Flagged Transactions`.
