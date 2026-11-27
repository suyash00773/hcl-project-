"""Tests for data cleaning, schema edge cases, and midnight boundary feature engineering."""

from __future__ import annotations

import pandas as pd
import pytest

from app.config import load_dataset_config
from app.services.data_cleaning import DataValidationError, clean_and_validate_dataframe
from app.services.feature_engineering import engineer_features


def _sample_df(rows: list[dict]) -> pd.DataFrame:
    base_cols = {f"V{i}": 0.1 * i for i in range(1, 29)}
    records = []
    for r in rows:
        rec = {"Time": 100.0, **base_cols, "Amount": 25.0, "Class": 0}
        rec.update(r)
        records.append(rec)
    return pd.DataFrame(records)


def test_empty_csv_raises_validation_error():
    cfg = load_dataset_config()
    with pytest.raises(DataValidationError, match="empty"):
        clean_and_validate_dataframe(pd.DataFrame(), "empty.csv", cfg)


def test_wrong_schema_raises_validation_error():
    cfg = load_dataset_config()
    bad_df = pd.DataFrame({"foo": [1, 2], "bar": [3, 4]})
    with pytest.raises(DataValidationError, match="Schema mismatch"):
        clean_and_validate_dataframe(bad_df, "bad_schema.csv", cfg)


def test_cleaning_handles_duplicates_missing_invalid_amounts_and_labels():
    cfg = load_dataset_config()
    row_valid = {"Time": 10.0, "Amount": 50.0, "Class": 0, "V1": 0.5}
    row_zero_amt = {"Time": 20.0, "Amount": 0.0, "Class": 1, "V1": -1.2}
    row_neg_amt = {"Time": 30.0, "Amount": -15.0, "Class": 0}
    row_bad_label = {"Time": 40.0, "Amount": 10.0, "Class": 9}
    row_missing_pca = {"Time": 50.0, "Amount": 35.0, "Class": 0, "V1": None}

    raw_df = _sample_df([row_valid, row_valid, row_zero_amt, row_neg_amt, row_bad_label, row_missing_pca])
    out = clean_and_validate_dataframe(raw_df, "dirty.csv", cfg)

    assert out.quality_report.rows_before_cleaning == 6
    assert out.quality_report.duplicate_rows == 1
    assert out.quality_report.invalid_amounts == 1
    assert out.quality_report.invalid_labels == 1
    assert out.quality_report.zero_amount_rows == 1
    assert out.quality_report.rows_after_cleaning == 3
    assert out.quality_report.status == "WARNING"
    assert not out.cleaned_df["V1"].isna().any()


def test_only_legitimate_records_sets_warning_and_zero_fraud():
    cfg = load_dataset_config()
    raw_df = _sample_df([
        {"Time": 100.0, "Amount": 12.0, "Class": 0},
        {"Time": 200.0, "Amount": 44.0, "Class": 0},
    ])
    out = clean_and_validate_dataframe(raw_df, "legit_only.csv", cfg)
    assert out.quality_report.fraud_rows == 0
    assert out.quality_report.legitimate_rows == 2
    assert out.quality_report.status == "WARNING"


def test_midnight_boundary_transition_2359_0000_0001():
    cfg = load_dataset_config()
    raw_df = _sample_df([
        {"Time": 86340.0, "Amount": 20.0, "Class": 0},  # 23:59:00 day 0
        {"Time": 86400.0, "Amount": 20.0, "Class": 0},  # 00:00:00 day 1
        {"Time": 86460.0, "Amount": 20.0, "Class": 1},  # 00:01:00 day 1
    ])
    cleaned = clean_and_validate_dataframe(raw_df, "midnight.csv", cfg).cleaned_df
    feat = engineer_features(cleaned, cfg, midnight_start_hour=0, midnight_end_hour=5)

    assert list(feat["tx_day"]) == [0, 1, 1]
    assert list(feat["tx_hour"]) == [23, 0, 0]
    assert list(feat["tx_minute"]) == [59, 0, 1]
    assert list(feat["is_midnight"]) == [0, 1, 1]
    assert list(feat["is_midnight_boundary"]) == [1, 1, 1]
    assert list(feat["time_bucket"]) == ["Evening (18-23)", "Late Night (00-05)", "Late Night (00-05)"]
