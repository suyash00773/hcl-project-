"""Tests for all 5 fraud rules, composite risk scoring, and evaluation metrics."""

from __future__ import annotations

import pandas as pd

from app.config import load_dataset_config
from app.services.data_cleaning import clean_and_validate_dataframe
from app.services.evaluation import evaluate_predictions
from app.services.feature_engineering import engineer_features
from app.services.fraud_rules import apply_fraud_rules


def _build_synthetic_test_df() -> pd.DataFrame:
    rows = []
    # 40 baseline daytime transactions around $25-$40
    for i in range(40):
        rec = {f"V{k}": 0.05 * ((i % 3) - 1) for k in range(1, 29)}
        rec.update({"Time": 36000.0 + i * 600.0, "Amount": 25.0 + (i % 5) * 3.0, "Class": 0})
        rows.append(rec)

    # Burst of 5 rapid transactions at 02:00 AM with same amount & PCA quadrant -> velocity + duplicate + midnight
    for j in range(5):
        rec = {f"V{k}": 0.2 for k in range(1, 29)}
        rec.update({"Time": 93600.0 + j * 10.0, "Amount": 19.99, "Class": 1 if j >= 3 else 0})
        rows.append(rec)

    # Extreme high-value outlier at 01:00 AM -> high_amount + midnight + outlier
    extreme = {f"V{k}": -9.5 if k <= 8 else 0.1 for k in range(1, 29)}
    extreme.update({"Time": 90000.0, "Amount": 4500.0, "Class": 1})
    rows.append(extreme)

    return pd.DataFrame(rows)


def test_all_five_fraud_rules_trigger_appropriately():
    cfg = load_dataset_config()
    raw_df = _build_synthetic_test_df()
    cleaned = clean_and_validate_dataframe(raw_df, "rules_test.csv", cfg).cleaned_df
    feat = engineer_features(cleaned, cfg, midnight_start_hour=0, midnight_end_hour=5)
    scored, _ = apply_fraud_rules(feat, cfg)

    assert scored["rule_high_amount"].sum() >= 1
    assert scored["rule_velocity"].sum() >= 2
    assert scored["rule_midnight"].sum() >= 6
    assert scored["rule_duplicate"].sum() >= 4
    assert scored["rule_outlier"].sum() >= 1

    # Extreme row at 01:00 AM with $4,500 should be High or Critical and flagged
    extreme_row = scored.loc[scored["Amount"] == 4500.0].iloc[0]
    assert extreme_row["rule_high_amount"] == 1
    assert extreme_row["rule_midnight"] == 1
    assert extreme_row["rule_outlier"] == 1
    assert extreme_row["fraud_flag"] == 1
    assert extreme_row["risk_level"] in {"High", "Critical"}
    assert "High Value Transaction" in extreme_row["triggered_rules_text"]


def test_evaluation_metrics_and_zero_division_safety():
    df_perfect = pd.DataFrame({
        "fraud_label": [1, 1, 0, 0, 0],
        "fraud_flag": [1, 0, 1, 0, 0],
    })
    m = evaluate_predictions(df_perfect)
    assert m.true_positives == 1
    assert m.false_negatives == 1
    assert m.false_positives == 1
    assert m.true_negatives == 2
    assert m.precision == 50.0
    assert m.recall == 50.0
    assert m.f1_score == 50.0

    # Zero-division safety when nothing is flagged and no fraud exists
    df_zero = pd.DataFrame({
        "fraud_label": [0, 0, 0],
        "fraud_flag": [0, 0, 0],
    })
    mz = evaluate_predictions(df_zero)
    assert mz.precision == 0.0
    assert mz.recall == 0.0
    assert mz.f1_score == 0.0
    assert mz.has_fraud_labels is False
