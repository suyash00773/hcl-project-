"""Data ingestion, schema validation, cleaning, and data-quality reporting."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.fraud import DataQualityCheckItem, DataQualityReport


class DataValidationError(ValueError):
    """Raised when an uploaded CSV fails structural or safety validation."""


@dataclass
class CleaningOutput:
    cleaned_df: pd.DataFrame
    quality_report: DataQualityReport
    column_mapping: dict[str, str]


def _resolve_column(df: pd.DataFrame, configured_name: str, fallbacks: list[str]) -> str | None:
    lower_map = {col.strip().lower(): col for col in df.columns}
    candidates = [configured_name] + fallbacks
    for cand in candidates:
        if cand in df.columns:
            return cand
        key = cand.strip().lower()
        if key in lower_map:
            return lower_map[key]
    return None


def clean_and_validate_dataframe(
    raw_df: pd.DataFrame,
    dataset_name: str,
    config: dict[str, Any],
    batch_id: str | None = None,
) -> CleaningOutput:
    """
    Validate schema, preserve an immutable copy of raw stats, clean anomalies,
    and produce an auditable DataQualityReport without silently discarding rows.
    """
    if raw_df is None or raw_df.empty:
        raise DataValidationError("The uploaded CSV is empty (0 rows). Please provide transaction records.")

    df = raw_df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    rows_before = int(len(df))
    col_count = int(len(df.columns))

    time_col = _resolve_column(df, config.get("time_column", "Time"), ["time", "tx_time", "timestamp", "seconds"])
    amount_col = _resolve_column(df, config.get("amount_column", "Amount"), ["amount", "tx_amount", "transaction_amount"])
    label_col = _resolve_column(df, config.get("label_column", "Class"), ["class", "is_fraud", "fraud", "label"])

    missing_required = []
    if not time_col:
        missing_required.append(config.get("time_column", "Time"))
    if not amount_col:
        missing_required.append(config.get("amount_column", "Amount"))
    if not label_col:
        missing_required.append(config.get("label_column", "Class"))

    if missing_required:
        raise DataValidationError(
            f"Schema mismatch: missing required column(s) {missing_required}. "
            f"Found columns: {list(df.columns)[:12]}"
        )

    assert time_col and amount_col and label_col
    column_mapping = {"time": time_col, "amount": amount_col, "label": label_col}

    # Standardize working column names internally while preserving dataset compatibility
    rename_map = {}
    if time_col != "Time":
        rename_map[time_col] = "Time"
    if amount_col != "Amount":
        rename_map[amount_col] = "Amount"
    if label_col != "Class":
        rename_map[label_col] = "Class"
    if rename_map:
        df = df.rename(columns=rename_map)

    pca_prefix = config.get("pca_feature_prefix", "V")
    pca_cols = [c for c in df.columns if c.startswith(pca_prefix) and c[len(pca_prefix):].isdigit()]
    numeric_cols = ["Time", "Amount"] + pca_cols

    cleaning_ops: list[str] = []
    warnings: list[str] = []

    # 1. Detect initial missing values before coercion
    initial_missing = int(df.isna().sum().sum())

    # 2. Coerce numeric columns and count invalid non-numeric values
    invalid_numeric_count = 0
    for col in numeric_cols:
        before_na = int(df[col].isna().sum())
        coerced = pd.to_numeric(df[col], errors="coerce")
        # Treat infinities as invalid numeric values too
        coerced = coerced.replace([np.inf, -np.inf], np.nan)
        after_na = int(coerced.isna().sum())
        invalid_numeric_count += max(0, after_na - before_na)
        df[col] = coerced

    if invalid_numeric_count > 0:
        cleaning_ops.append(
            f"Detected and coerced {invalid_numeric_count} non-numeric or infinite values across numeric columns to NaN."
        )

    # 3. Validate Fraud Labels (must be 0 or 1)
    label_numeric = pd.to_numeric(df["Class"], errors="coerce")
    valid_labels = set(config.get("cleaning", {}).get("valid_labels", [0, 1]))
    valid_label_mask = label_numeric.notna() & label_numeric.isin(valid_labels) & (label_numeric == label_numeric.round())
    invalid_labels_count = int((~valid_label_mask).sum())
    if invalid_labels_count > 0:
        df = df.loc[valid_label_mask].copy()
        cleaning_ops.append(
            f"Removed {invalid_labels_count} row(s) with missing or invalid fraud labels (valid values: {sorted(valid_labels)})."
        )
    else:
        cleaning_ops.append("Validated all fraud labels against allowed binary classes {0, 1} (0 invalid).")
    df["Class"] = label_numeric.loc[df.index].astype(int)

    # 4. Validate Time and Amount
    invalid_time_mask = df["Time"].isna() | (df["Time"] < 0)
    invalid_time_count = int(invalid_time_mask.sum())
    if invalid_time_count > 0:
        df = df.loc[~invalid_time_mask].copy()
        cleaning_ops.append(f"Removed {invalid_time_count} row(s) with missing or negative timestamps.")

    zero_amount_rows = int((df["Amount"] == 0).sum())
    invalid_amount_mask = df["Amount"].isna() | (df["Amount"] < 0)
    invalid_amounts_count = int(invalid_amount_mask.sum())
    if invalid_amounts_count > 0:
        df = df.loc[~invalid_amount_mask].copy()
        cleaning_ops.append(
            f"Removed {invalid_amounts_count} row(s) with missing or negative transaction amounts."
        )
    if zero_amount_rows > 0:
        cleaning_ops.append(
            f"Retained {zero_amount_rows} zero-amount ($0.00) transaction(s) as valid card verification events."
        )

    # 5. Impute missing PCA feature values with column median (preserving transactions)
    pca_missing_imputed = 0
    for col in pca_cols:
        col_na = int(df[col].isna().sum())
        if col_na > 0:
            median_val = float(df[col].median()) if df[col].notna().any() else 0.0
            df[col] = df[col].fillna(median_val)
            pca_missing_imputed += col_na
    if pca_missing_imputed > 0:
        cleaning_ops.append(
            f"Imputed {pca_missing_imputed} missing PCA feature value(s) using column medians."
        )

    if df.empty:
        raise DataValidationError(
            "No valid rows remained after data validation and cleaning. Check numeric columns and fraud labels."
        )

    # 6. Detect & remove exact duplicate rows (all columns identical)
    exact_dup_mask = df.duplicated(keep="first")
    duplicate_rows_count = int(exact_dup_mask.sum())
    if duplicate_rows_count > 0 and config.get("cleaning", {}).get("drop_exact_duplicates", True):
        df = df.loc[~exact_dup_mask].copy()
        cleaning_ops.append(
            f"Removed {duplicate_rows_count} exact duplicate row(s) while preserving near-duplicate sequences for Rule 4."
        )
    else:
        cleaning_ops.append("Checked exact row duplicates (0 exact duplicate rows dropped).")

    # Sort chronologically for deterministic SQL window & velocity calculation
    df = df.sort_values("Time", kind="mergesort").reset_index(drop=True)
    df.insert(0, "transaction_id", np.arange(1, len(df) + 1, dtype=np.int64))

    rows_after = int(len(df))
    fraud_rows = int((df["Class"] == 1).sum())
    legit_rows = int((df["Class"] == 0).sum())
    fraud_pct = round((fraud_rows / rows_after) * 100.0, 4) if rows_after else 0.0

    if fraud_rows == 0:
        warnings.append(
            "Dataset contains 0 labelled fraud transactions (Class=1). Precision/Recall cannot identify true positives."
        )
    if duplicate_rows_count > 0 or initial_missing > 0 or invalid_amounts_count > 0 or invalid_labels_count > 0:
        warnings.append("Anomalies were detected and cleaned during ingestion; review the cleaning audit log.")

    # Determine Quality Status
    if rows_after == 0:
        status = "FAIL"
    elif (
        invalid_labels_count > 0
        or invalid_amounts_count > 0
        or duplicate_rows_count > 0
        or initial_missing > 0
        or fraud_rows == 0
    ):
        status = "WARNING"
    else:
        status = "PASS"

    min_t = float(df["Time"].min())
    max_t = float(df["Time"].max())
    time_range_str = f"{min_t:,.1f}s – {max_t:,.1f}s ({(max_t - min_t) / 3600.0:.1f} hrs)"
    avg_amt = round(float(df["Amount"].mean()), 2)
    max_amt = round(float(df["Amount"].max()), 2)

    checks = [
        DataQualityCheckItem(check="Total Raw Rows", result=rows_before, detail="Input CSV record count prior to cleaning"),
        DataQualityCheckItem(check="Exact Duplicate Rows", result=duplicate_rows_count, detail="100% identical rows removed during deduplication"),
        DataQualityCheckItem(check="Missing Values", result=initial_missing, detail="Null/empty cells detected in raw input"),
        DataQualityCheckItem(check="Invalid Numeric Values", result=invalid_numeric_count, detail="Non-numeric or +/-Inf values coerced"),
        DataQualityCheckItem(check="Invalid Amounts", result=invalid_amounts_count, detail="Negative or non-numeric transaction amounts"),
        DataQualityCheckItem(check="Invalid Labels", result=invalid_labels_count, detail="Rows with Class outside {0, 1}"),
        DataQualityCheckItem(check="Zero-Amount Rows ($0.00)", result=zero_amount_rows, detail="Retained as valid zero-value card checks"),
        DataQualityCheckItem(check="Clean Rows", result=rows_after, detail="Validated rows passed to feature engineering"),
        DataQualityCheckItem(check="Fraud Rows (Class = 1)", result=fraud_rows, detail=f"{fraud_pct:.4f}% of cleaned dataset"),
        DataQualityCheckItem(check="Legitimate Rows (Class = 0)", result=legit_rows, detail=f"{100.0 - fraud_pct:.4f}% of cleaned dataset"),
    ]

    resolved_batch_id = batch_id or f"batch-{uuid.uuid4().hex[:10]}"

    report = DataQualityReport(
        batch_id=resolved_batch_id,
        dataset_name=dataset_name,
        status=status,
        rows_before_cleaning=rows_before,
        rows_after_cleaning=rows_after,
        duplicate_rows=duplicate_rows_count,
        missing_values=initial_missing,
        invalid_numeric_values=invalid_numeric_count,
        invalid_amounts=invalid_amounts_count,
        invalid_labels=invalid_labels_count,
        zero_amount_rows=zero_amount_rows,
        fraud_rows=fraud_rows,
        legitimate_rows=legit_rows,
        fraud_percentage=fraud_pct,
        column_count=col_count,
        time_range_seconds=time_range_str,
        avg_amount=avg_amt,
        max_amount=max_amt,
        checks=checks,
        cleaning_operations=cleaning_ops,
        warnings=warnings,
    )

    return CleaningOutput(cleaned_df=df, quality_report=report, column_mapping=column_mapping)
