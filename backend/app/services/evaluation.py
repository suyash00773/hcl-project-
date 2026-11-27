"""Confusion matrix evaluation, imbalanced metrics, and dynamic insight generation."""

from __future__ import annotations

import pandas as pd

from app.schemas.fraud import (
    ConfusionMatrixMetrics,
    DataQualityReport,
    InsightsSummary,
)


def _safe_div(num: float, den: float) -> float:
    return (num / den) if den > 0 else 0.0


def evaluate_predictions(df: pd.DataFrame) -> ConfusionMatrixMetrics:
    """Compute confusion matrix and imbalanced classification metrics safely."""
    y_true = df["fraud_label"].astype(int)
    y_pred = df["fraud_flag"].astype(int)

    tp = int(((y_pred == 1) & (y_true == 1)).sum())
    tn = int(((y_pred == 0) & (y_true == 0)).sum())
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    fn = int(((y_pred == 0) & (y_true == 1)).sum())

    total = len(df)
    has_fraud = bool((y_true == 1).any())

    precision = round(_safe_div(tp, tp + fp) * 100.0, 2)
    recall = round(_safe_div(tp, tp + fn) * 100.0, 2)
    f1 = round(_safe_div(2.0 * precision * recall, precision + recall), 2) if (precision + recall) > 0 else 0.0
    accuracy = round(_safe_div(tp + tn, total) * 100.0, 2)
    specificity = round(_safe_div(tn, tn + fp) * 100.0, 2)
    fpr = round(_safe_div(fp, fp + tn) * 100.0, 4)

    fraud_rate = round(_safe_div(int((y_true == 1).sum()), total) * 100.0, 4)
    if not has_fraud:
        note = (
            "This dataset contains 0 labelled fraud cases (Class=1). Precision, Recall, and F1-score are 0.0% "
            "because no positive ground-truth instances exist to confirm true positives."
        )
    else:
        note = (
            f"Because fraudulent transactions make up only {fraud_rate:.4f}% of records, a naive all-legitimate model "
            f"would score {100.0 - fraud_rate:.2f}% accuracy while catching 0% of fraud. Precision ({precision:.2f}%), "
            f"Recall ({recall:.2f}%), and F1 ({f1:.2f}%) evaluate true fraud capture vs. analyst alert fatigue."
        )

    return ConfusionMatrixMetrics(
        true_positives=tp,
        true_negatives=tn,
        false_positives=fp,
        false_negatives=fn,
        precision=precision,
        recall=recall,
        f1_score=f1,
        accuracy=accuracy,
        specificity=specificity,
        fraud_detection_rate=recall,
        false_positive_rate=fpr,
        has_fraud_labels=has_fraud,
        imbalance_note=note,
    )


def generate_insights_summary(
    df: pd.DataFrame,
    metrics: ConfusionMatrixMetrics,
    quality: DataQualityReport,
) -> InsightsSummary:
    """Generate factual, data-driven insights strictly from computed DataFrame values."""
    total = len(df)
    fraud_count = int((df["fraud_label"] == 1).sum())
    flagged_count = int((df["fraud_flag"] == 1).sum())
    fraud_pct = (fraud_count / total * 100.0) if total else 0.0
    flagged_pct = (flagged_count / total * 100.0) if total else 0.0

    volume_insight = (
        f"Processed {total:,} cleaned transactions with {fraud_count:,} actual fraud cases "
        f"({fraud_pct:.4f}% fraud rate) and {flagged_count:,} rule-flagged alerts ({flagged_pct:.2f}%)."
    )

    # Rule with highest trigger count
    rule_cols = {
        "High Value Transaction": "rule_high_amount",
        "Velocity Anomaly": "rule_velocity",
        "Midnight / Unusual Time": "rule_midnight",
        "Duplicate / Suspicious": "rule_duplicate",
        "Statistical Outlier": "rule_outlier",
    }
    rule_counts = {name: int(df[col].sum()) for name, col in rule_cols.items()}
    top_rule_name, top_rule_hits = max(rule_counts.items(), key=lambda x: x[1])
    rule_precisions = {}
    for name, col in rule_cols.items():
        hits = int(df[col].sum())
        tp_r = int(((df[col] == 1) & (df["fraud_label"] == 1)).sum())
        rule_precisions[name] = round((tp_r / hits * 100.0), 2) if hits > 0 else 0.0
    best_prec_rule = max(rule_precisions.items(), key=lambda x: x[1])

    fraud_pattern_insight = (
        f"The {top_rule_name} rule triggered most frequently ({top_rule_hits:,} alerts), while "
        f"{best_prec_rule[0]} achieved the highest standalone rule precision ({best_prec_rule[1]:.2f}%)."
    )

    # Time-based insight
    hourly = df.groupby("tx_hour").agg(
        total=("transaction_id", "count"),
        flagged=("fraud_flag", "sum"),
        fraud=("fraud_label", "sum"),
    )
    peak_flag_hour = int(hourly["flagged"].idxmax()) if not hourly.empty else 0
    peak_flag_count = int(hourly["flagged"].max()) if not hourly.empty else 0
    if fraud_count > 0:
        hourly["fraud_rate"] = hourly["fraud"] / hourly["total"] * 100.0
        peak_fraud_hour = int(hourly["fraud_rate"].idxmax())
        peak_fraud_rate = float(hourly["fraud_rate"].max())
        time_insight = (
            f"The highest concentration of flagged transactions occurred at hour {peak_flag_hour:02d}:00 "
            f"({peak_flag_count:,} alerts), while peak actual fraud rate ({peak_fraud_rate:.2f}%) occurred at {peak_fraud_hour:02d}:00."
        )
    else:
        time_insight = (
            f"The highest concentration of flagged transactions occurred at hour {peak_flag_hour:02d}:00 "
            f"({peak_flag_count:,} alerts); no labelled fraud instances exist in this dataset."
        )

    # Amount-based insight
    avg_legit = float(df.loc[df["fraud_label"] == 0, "Amount"].mean()) if (df["fraud_label"] == 0).any() else 0.0
    if fraud_count > 0:
        avg_fraud = float(df.loc[df["fraud_label"] == 1, "Amount"].mean())
        max_fraud = float(df.loc[df["fraud_label"] == 1, "Amount"].max())
        amount_insight = (
            f"Fraudulent transactions averaged ${avg_fraud:,.2f} (max ${max_fraud:,.2f}) compared to "
            f"${avg_legit:,.2f} for legitimate transactions."
        )
    else:
        amount_insight = (
            f"Legitimate transactions averaged ${avg_legit:,.2f} with a maximum of ${float(df['Amount'].max()):,.2f}."
        )

    rule_perf_insight = (
        f"The composite rule engine achieved {metrics.precision:.2f}% precision, {metrics.recall:.2f}% recall, "
        f"and {metrics.f1_score:.2f}% F1-score (TP={metrics.true_positives}, FP={metrics.false_positives}, FN={metrics.false_negatives})."
    )

    dq_insight = (
        f"Data quality status is {quality.status}: {quality.rows_before_cleaning:,} raw rows cleaned to "
        f"{quality.rows_after_cleaning:,} valid rows ({quality.duplicate_rows:,} exact duplicates, "
        f"{quality.missing_values:,} missing cells, {quality.invalid_amounts + quality.invalid_labels:,} invalid records)."
    )

    return InsightsSummary(
        transaction_volume_insight=volume_insight,
        fraud_pattern_insight=fraud_pattern_insight,
        time_based_insight=time_insight,
        amount_based_insight=amount_insight,
        rule_performance_insight=rule_perf_insight,
        data_quality_insight=dq_insight,
    )
