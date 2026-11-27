"""
Fetch the authentic ULB Credit Card Fraud Detection dataset (284,807 rows, Time, V1-V28, Amount, Class)
and build a stratified chronological demo dataset:
  data/raw/creditcard_demo.csv (10% stratified sample = ~28,481 rows, preserving ~0.172% fraud rate).
Pass --full to also save data/raw/creditcard_full.csv.
"""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path
import pandas as pd


HF_ULB_URL = (
    "https://huggingface.co/Fikireyt/deep-learning-fraud-detection/resolve/"
    "9fc39a48ae1496ccd2e3d7d773a6dfe8eacbcbe5/dataset/creditcard.csv"
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare ULB Credit Card Fraud demo dataset.")
    parser.add_argument("--full", action="store_true", help="Also keep the full 284,807-row CSV.")
    parser.add_argument("--sample-frac", type=float, default=0.10, help="Stratified fraction for demo CSV.")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent.parent
    raw_dir = root_dir / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    full_path = raw_dir / "creditcard_full.csv"
    demo_path = raw_dir / "creditcard_demo.csv"

    if not full_path.exists():
        print(f"Downloading authentic ULB Credit Card Fraud dataset from HuggingFace mirror...", flush=True)
        try:
            urllib.request.urlretrieve(HF_ULB_URL, full_path)
        except Exception as exc:
            print(f"HuggingFace download failed ({exc}); falling back to OpenML ID 1597...", flush=True)
            from sklearn.datasets import fetch_openml
            dataset = fetch_openml(data_id=1597, as_frame=True, parser="auto")
            df_openml = dataset.frame.copy()
            df_openml["Class"] = (
                df_openml["Class"].astype(str).str.strip().str.replace("'", "", regex=False).astype(int)
            )
            df_openml.to_csv(full_path, index=False)

    print("Loading raw CSV to create stratified chronological demo sample...", flush=True)
    df = pd.read_csv(full_path)
    df["Class"] = df["Class"].astype(int)
    print(f"Full dataset shape: {df.shape}, Fraud cases: {int(df['Class'].sum())}", flush=True)

    fraud_df = df[df["Class"] == 1]
    legit_df = df[df["Class"] == 0]

    fraud_sample = fraud_df.sample(frac=args.sample_frac, random_state=42)
    legit_sample = legit_df.sample(frac=args.sample_frac, random_state=42)

    demo_df = (
        pd.concat([fraud_sample, legit_sample], axis=0)
        .sort_values("Time", kind="mergesort")
        .reset_index(drop=True)
    )

    v_cols = [f"V{i}" for i in range(1, 29) if f"V{i}" in demo_df.columns]
    for col in v_cols:
        demo_df[col] = demo_df[col].round(6)
    demo_df["Amount"] = demo_df["Amount"].round(2)
    demo_df["Time"] = demo_df["Time"].round(1)

    demo_df.to_csv(demo_path, index=False)
    size_mb = demo_path.stat().st_size / (1024 * 1024)
    print(
        f"Saved stratified demo dataset to {demo_path} "
        f"({len(demo_df):,} rows, {size_mb:.2f} MB, {int(demo_df['Class'].sum())} fraud cases, "
        f"{demo_df['Class'].mean() * 100:.4f}% fraud rate)",
        flush=True,
    )

    if not args.full and full_path.exists():
        full_path.unlink()
        print("Removed temporary full 150MB CSV to keep repository lightweight (use --full to keep it).", flush=True)


if __name__ == "__main__":
    main()
