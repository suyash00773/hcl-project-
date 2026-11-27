"""Feature engineering with accurate midnight boundary handling and behavioral cohorts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd


def assign_time_bucket(hour: int) -> str:
    if 0 <= hour <= 5:
        return "Late Night (00-05)"
    if 6 <= hour <= 11:
        return "Morning (06-11)"
    if 12 <= hour <= 17:
        return "Afternoon (12-17)"
    return "Evening (18-23)"


def assign_amount_tier(amount: float) -> str:
    if amount < 10.0:
        return "Micro (<$10)"
    if amount < 50.0:
        return "Small ($10-$49.99)"
    if amount < 200.0:
        return "Medium ($50-$199.99)"
    if amount < 500.0:
        return "Elevated ($200-$499.99)"
    return "High ($500+)"


def engineer_features(
    df: pd.DataFrame,
    config: dict[str, Any],
    midnight_start_hour: int = 0,
    midnight_end_hour: int = 5,
) -> pd.DataFrame:
    """
    Create time, amount, midnight-boundary, and derived velocity-cohort features
    using vectorized Pandas/NumPy operations.
    """
    out = df.copy()
    tx_seconds = out["Time"].to_numpy(dtype=np.float64)

    # Exact integer arithmetic avoids floating-point 23:59 -> 00:00 wrap errors
    whole_seconds = np.floor(tx_seconds).astype(np.int64)
    tx_day = whole_seconds // 86400
    seconds_in_day = whole_seconds % 86400
    tx_hour = (seconds_in_day // 3600).astype(int)
    tx_minute = ((seconds_in_day % 3600) // 60).astype(int)
    time_id = (tx_day * 1440) + (tx_hour * 60) + tx_minute

    ref_iso = config.get("reference_start_datetime", "2023-09-01T00:00:00")
    ref_ts = pd.Timestamp(datetime.fromisoformat(ref_iso))
    timestamps = ref_ts + pd.to_timedelta(tx_seconds, unit="s")

    out["tx_time_seconds"] = np.round(tx_seconds, 2)
    out["tx_timestamp_iso"] = timestamps.strftime("%Y-%m-%dT%H:%M:%S")
    out["tx_day"] = tx_day
    out["tx_hour"] = tx_hour
    out["tx_minute"] = tx_minute
    out["time_id"] = time_id

    # Midnight window check supports wrap-around windows (e.g. 23 -> 5)
    if midnight_start_hour <= midnight_end_hour:
        is_midnight = (tx_hour >= midnight_start_hour) & (tx_hour <= midnight_end_hour)
    else:
        is_midnight = (tx_hour >= midnight_start_hour) | (tx_hour <= midnight_end_hour)

    out["is_midnight"] = is_midnight.astype(int)
    out["is_midnight_boundary"] = (
        ((tx_hour == 23) & (tx_minute >= 55)) | ((tx_hour == 0) & (tx_minute <= 5))
    ).astype(int)

    # Vectorized time bucket assignment
    out["time_bucket"] = np.select(
        [
            (tx_hour >= 0) & (tx_hour <= 5),
            (tx_hour >= 6) & (tx_hour <= 11),
            (tx_hour >= 12) & (tx_hour <= 17),
        ],
        [
            "Late Night (00-05)",
            "Morning (06-11)",
            "Afternoon (12-17)",
        ],
        default="Evening (18-23)",
    )

    amounts = out["Amount"].to_numpy(dtype=np.float64)
    out["amount_tier"] = np.select(
        [
            amounts < 10.0,
            amounts < 50.0,
            amounts < 200.0,
            amounts < 500.0,
        ],
        [
            "Micro (<$10)",
            "Small ($10-$49.99)",
            "Medium ($50-$199.99)",
            "Elevated ($200-$499.99)",
        ],
        default="High ($500+)",
    )

    # Derived behavioral cohort for SQL/Pandas velocity analysis
    # Explicitly documented: ULB dataset anonymizes cardholder PANs via PCA V1..V28.
    # Grouping by quantized amount band + primary PCA quadrant creates a reproducible proxy cohort.
    amt_band = np.select(
        [amounts < 10, amounts < 50, amounts < 200, amounts < 500, amounts < 1000],
        ["A0", "A1", "A2", "A3", "A4"],
        default="A5",
    )
    pca_bits = []
    for col in ("V1", "V2", "V3", "V4", "V5", "V6"):
        if col in out.columns:
            pca_bits.append(np.where(out[col].to_numpy(dtype=np.float64) >= 0, "1", "0"))
    if pca_bits:
        pca_sig = pd.Series(pca_bits[0])
        for arr in pca_bits[1:]:
            pca_sig = pca_sig + pd.Series(arr)
        out["velocity_group_key"] = pd.Series(amt_band).astype(str) + "|PCA_" + pca_sig
    else:
        out["velocity_group_key"] = pd.Series(amt_band).astype(str) + "|NO_PCA"

    return out
