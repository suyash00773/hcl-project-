"""Explainable 5-rule fraud detection engine and composite risk scoring."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _compute_rolling_velocity(df: pd.DataFrame, window_seconds: int) -> np.ndarray:
    """
    Vectorized sliding-window count per derived velocity_group_key matching:
    COUNT(*) OVER (PARTITION BY velocity_group_key ORDER BY tx_time_seconds
                   RANGE BETWEEN <window_seconds> PRECEDING AND CURRENT ROW).
    """
    counts = np.ones(len(df), dtype=np.int64)
    times = df["tx_time_seconds"].to_numpy(dtype=np.float64)
    groups = df["velocity_group_key"].to_numpy()

    # Group indices preserving row order (already sorted by Time)
    order = np.argsort(groups, kind="mergesort")
    sorted_groups = groups[order]
    split_points = np.flatnonzero(sorted_groups[1:] != sorted_groups[:-1]) + 1
    group_slices = np.split(order, split_points) if len(order) > 0 else []

    for idx_arr in group_slices:
        if len(idx_arr) <= 1:
            continue
        t_sub = times[idx_arr]
        # Ensure chronological sub-order
        sub_order = np.argsort(t_sub, kind="mergesort")
        ordered_idx = idx_arr[sub_order]
        t_ord = t_sub[sub_order]

        left = 0
        for right in range(len(t_ord)):
            while t_ord[right] - t_ord[left] > window_seconds:
                left += 1
            counts[ordered_idx[right]] = right - left + 1

    return counts


def _compute_duplicate_suspects(df: pd.DataFrame, time_window_seconds: int) -> tuple[np.ndarray, np.ndarray]:
    """
    Detect suspicious repeat transactions sharing identical 2-decimal Amount
    and velocity_group_key within `time_window_seconds`.
    Returns (is_duplicate_suspect, seconds_since_prev_match).
    """
    n = len(df)
    is_dup = np.zeros(n, dtype=np.int64)
    gaps = np.full(n, np.nan, dtype=np.float64)

    rounded_amt = np.round(df["Amount"].to_numpy(dtype=np.float64), 2)
    keys = pd.Series(rounded_amt).astype(str) + "|" + df["velocity_group_key"].astype(str)
    times = df["tx_time_seconds"].to_numpy(dtype=np.float64)

    last_seen: dict[str, float] = {}
    for i in range(n):
        k = keys.iat[i]
        t = times[i]
        if k in last_seen:
            gap = t - last_seen[k]
            if 0.0 <= gap <= time_window_seconds:
                is_dup[i] = 1
                gaps[i] = round(gap, 2)
        last_seen[k] = t

    return is_dup, gaps


def apply_fraud_rules(
    df: pd.DataFrame,
    config: dict[str, Any],
    weights_override: dict[str, int] | None = None,
    flag_threshold_score: float | None = None,
    velocity_window_seconds: int | None = None,
    velocity_min_count: int | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Apply 5 statistical and domain-driven fraud rules, compute risk_score (0..110+),
    classify risk_level, and attach row-level human-readable explanations.
    """
    out = df.copy()
    rules_cfg = config.get("rules", {})

    weights = {
        "high_amount": int(rules_cfg.get("high_value", {}).get("weight", 25)),
        "velocity": int(rules_cfg.get("velocity", {}).get("weight", 30)),
        "midnight": int(rules_cfg.get("midnight", {}).get("weight", 15)),
        "duplicate": int(rules_cfg.get("duplicate", {}).get("weight", 20)),
        "outlier": int(rules_cfg.get("outlier", {}).get("weight", 20)),
    }
    if weights_override:
        weights.update({k: int(v) for k, v in weights_override.items() if k in weights})

    flag_thresh = float(
        flag_threshold_score if flag_threshold_score is not None else config.get("flag_threshold_score", 45)
    )

    # ------------------------------------------------------------------
    # Rule 1: High Value Transaction (IQR Upper Fence + Percentile)
    # ------------------------------------------------------------------
    amounts = out["Amount"].to_numpy(dtype=np.float64)
    q1 = float(np.percentile(amounts, 25))
    q3 = float(np.percentile(amounts, 75))
    iqr = max(q3 - q1, 1.0)
    iqr_mult = float(rules_cfg.get("high_value", {}).get("iqr_multiplier", 3.0))
    pct_val = float(rules_cfg.get("high_value", {}).get("percentile", 95))
    p_thresh = float(np.percentile(amounts, pct_val))
    iqr_fence = q3 + iqr_mult * iqr
    high_amount_threshold = round(max(p_thresh, iqr_fence, 250.0 if p_thresh < 250.0 else p_thresh), 2)
    # Use pure statistical max(p_thresh, iqr_fence) whenever dataset is non-degenerate
    high_amount_threshold = round(max(p_thresh, iqr_fence), 2)
    if high_amount_threshold <= 0:
        high_amount_threshold = round(float(np.mean(amounts) + 2.0 * np.std(amounts)), 2)

    rule_high_amount = (amounts >= high_amount_threshold).astype(int)

    # ------------------------------------------------------------------
    # Rule 2: Velocity Check (Rolling 300s cohort count)
    # ------------------------------------------------------------------
    vel_win = int(
        velocity_window_seconds
        if velocity_window_seconds is not None
        else rules_cfg.get("velocity", {}).get("window_seconds", 300)
    )
    vel_min = int(
        velocity_min_count
        if velocity_min_count is not None
        else rules_cfg.get("velocity", {}).get("min_tx_in_window", 4)
    )
    velocity_counts = _compute_rolling_velocity(out, vel_win)
    rule_velocity = (velocity_counts >= vel_min).astype(int)

    # ------------------------------------------------------------------
    # Rule 3: Midnight / Unusual Time Pattern
    # ------------------------------------------------------------------
    rule_midnight = out["is_midnight"].to_numpy(dtype=int)

    # ------------------------------------------------------------------
    # Rule 4: Duplicate / Suspicious Repeat Pattern
    # ------------------------------------------------------------------
    dup_win = int(rules_cfg.get("duplicate", {}).get("time_window_seconds", 120))
    is_dup_suspect, dup_gaps = _compute_duplicate_suspects(out, dup_win)
    rule_duplicate = is_dup_suspect.astype(int)

    # ------------------------------------------------------------------
    # Rule 5: Statistical Outlier (Multi-component IQR + Robust Z-score)
    # ------------------------------------------------------------------
    pca_cols = [c for c in out.columns if c.startswith("V") and c[1:].isdigit()]
    outlier_cfg = rules_cfg.get("outlier", {})
    out_iqr_mult = float(outlier_cfg.get("iqr_multiplier", 1.5))
    z_thresh = float(outlier_cfg.get("pca_z_threshold", 3.5))
    min_anom_comps = int(outlier_cfg.get("min_anomalous_components", 3))

    if pca_cols:
        pca_matrix = out[pca_cols].to_numpy(dtype=np.float64)
        p_q1 = np.percentile(pca_matrix, 25, axis=0)
        p_q3 = np.percentile(pca_matrix, 75, axis=0)
        p_iqr = np.maximum(p_q3 - p_q1, 1e-6)
        lower_fence = p_q1 - out_iqr_mult * p_iqr
        upper_fence = p_q3 + out_iqr_mult * p_iqr

        outside_iqr = (pca_matrix < lower_fence) | (pca_matrix > upper_fence)
        anomalous_comp_count = outside_iqr.sum(axis=1)

        medians = np.median(pca_matrix, axis=0)
        mads = np.maximum(np.median(np.abs(pca_matrix - medians), axis=0) * 1.4826, 1e-3)
        robust_z = np.abs(pca_matrix - medians) / mads
        outlier_score = np.round(np.sqrt(np.mean(np.square(robust_z), axis=1)), 4)

        rule_outlier = ((anomalous_comp_count >= min_anom_comps) & (outlier_score >= z_thresh)).astype(int)
    else:
        # Fallback if dataset has no V1..V28 columns: amount IQR/robust z-score
        med_a = float(np.median(amounts))
        mad_a = max(float(np.median(np.abs(amounts - med_a))) * 1.4826, 1.0)
        outlier_score = np.round(np.abs(amounts - med_a) / mad_a, 4)
        anomalous_comp_count = (outlier_score >= z_thresh).astype(int)
        rule_outlier = (outlier_score >= z_thresh).astype(int)

    # ------------------------------------------------------------------
    # Composite Fraud Risk Score & Classification
    # ------------------------------------------------------------------
    risk_score = (
        rule_high_amount * weights["high_amount"]
        + rule_velocity * weights["velocity"]
        + rule_midnight * weights["midnight"]
        + rule_duplicate * weights["duplicate"]
        + rule_outlier * weights["outlier"]
    ).astype(float)

    risk_thresholds = config.get("risk_thresholds", {"medium": 25, "high": 50, "critical": 75})
    med_t = float(risk_thresholds.get("medium", 25))
    high_t = float(risk_thresholds.get("high", 50))
    crit_t = float(risk_thresholds.get("critical", 75))

    risk_level = np.select(
        [
            risk_score >= crit_t,
            risk_score >= high_t,
            risk_score >= med_t,
        ],
        ["Critical", "High", "Medium"],
        default="Low",
    )

    risk_profile_id = np.select(
        [
            risk_score >= crit_t,
            risk_score >= high_t,
            risk_score >= med_t,
        ],
        [4, 3, 2],
        default=1,
    )

    fraud_flag = (risk_score >= flag_thresh).astype(int)

    out["rule_high_amount"] = rule_high_amount
    out["rule_velocity"] = rule_velocity
    out["rule_midnight"] = rule_midnight
    out["rule_duplicate"] = rule_duplicate
    out["rule_outlier"] = rule_outlier
    out["velocity_tx_count"] = velocity_counts
    out["outlier_score"] = outlier_score
    out["anomalous_pca_count"] = anomalous_comp_count
    out["is_duplicate_suspect"] = is_dup_suspect
    out["duplicate_gap_seconds"] = dup_gaps
    out["risk_score"] = risk_score
    out["risk_level"] = risk_level
    out["risk_profile_id"] = risk_profile_id
    out["fraud_flag"] = fraud_flag
    out["fraud_label"] = out["Class"].astype(int)

    # Build human-readable trigger list & explanation summary
    triggered_texts: list[str] = []
    explanations: list[str] = []
    hours = out["tx_hour"].to_numpy()
    mins = out["tx_minute"].to_numpy()

    for i in range(len(out)):
        names: list[str] = []
        reasons: list[str] = []
        if rule_high_amount[i]:
            names.append("High Value Transaction")
            reasons.append(f"Amount ${amounts[i]:,.2f} >= threshold ${high_amount_threshold:,.2f}")
        if rule_velocity[i]:
            names.append("Velocity Anomaly")
            reasons.append(f"{velocity_counts[i]} cohort transactions within {vel_win}s window")
        if rule_midnight[i]:
            names.append("Midnight / Unusual Time")
            reasons.append(f"Occurred during unusual hours ({hours[i]:02d}:{mins[i]:02d})")
        if rule_duplicate[i]:
            names.append("Duplicate / Suspicious")
            gap_val = dup_gaps[i]
            gap_str = f"{gap_val:.1f}s" if not np.isnan(gap_val) else f"<={dup_win}s"
            reasons.append(f"Matching amount/cohort signature repeated within {gap_str}")
        if rule_outlier[i]:
            names.append("Statistical Outlier")
            reasons.append(
                f"Outlier score {outlier_score[i]:.2f} ({anomalous_comp_count[i]} anomalous components)"
            )

        if names:
            triggered_texts.append(", ".join(names))
            status_word = "Flagged" if fraud_flag[i] else "Elevated risk"
            explanations.append(f"{status_word} (score {int(risk_score[i])}): " + "; ".join(reasons) + ".")
        else:
            triggered_texts.append("None")
            explanations.append("No fraud rules triggered; transaction aligns with baseline distribution.")

    out["triggered_rules_text"] = triggered_texts
    out["explanation_summary"] = explanations

    active_metadata = {
        "weights": weights,
        "flag_threshold_score": flag_thresh,
        "high_amount_threshold": high_amount_threshold,
        "high_amount_p95": round(p_thresh, 2),
        "high_amount_iqr_fence": round(iqr_fence, 2),
        "velocity_window_seconds": vel_win,
        "velocity_min_count": vel_min,
        "duplicate_window_seconds": dup_win,
        "outlier_z_threshold": z_thresh,
        "risk_thresholds": risk_thresholds,
    }
    return out, active_metadata
