"""Integration tests for FastAPI endpoints using TestClient."""

from __future__ import annotations

import io
import tempfile
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.services.pipeline import pipeline_state


@pytest.fixture(autouse=True)
def _isolated_pipeline_data(tmp_path: Path, monkeypatch):
    # Ensure tests run cleanly against an isolated SQLite DB & synthetic CSV without clobbering prod DB
    db_file = tmp_path / "test_fraud.db"
    cleaned_file = tmp_path / "cleaned.csv"
    pbi_file = tmp_path / "pbi.csv"
    demo_file = tmp_path / "demo.csv"

    rows = []
    for i in range(30):
        rec = {f"V{k}": 0.1 * ((i % 4) - 1.5) for k in range(1, 29)}
        rec.update({"Time": float(i * 1800), "Amount": 30.0 + i * 2.0, "Class": 0})
        rows.append(rec)
    # Add 2 fraudulent transactions
    f1 = {f"V{k}": -8.0 if k <= 6 else 0.2 for k in range(1, 29)}
    f1.update({"Time": 3600.0, "Amount": 1800.0, "Class": 1})
    f2 = {f"V{k}": -7.5 if k <= 6 else 0.2 for k in range(1, 29)}
    f2.update({"Time": 3620.0, "Amount": 1800.0, "Class": 1})
    rows.extend([f1, f2])
    pd.DataFrame(rows).to_csv(demo_file, index=False)

    test_settings = Settings(
        sqlite_db_path=str(db_file),
        cleaned_dataset_path=str(cleaned_file),
        powerbi_export_path=str(pbi_file),
        demo_dataset_path=str(demo_file),
    )

    monkeypatch.setattr("app.config.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.database.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.services.pipeline.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.api.routes_analysis.get_settings", lambda: test_settings)
    monkeypatch.setattr("app.main.get_settings", lambda: test_settings)

    pipeline_state.load_demo_dataset(settings=test_settings)
    yield


def test_health_summary_metrics_and_quality_endpoints():
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_summary = client.get("/api/summary")
    assert r_summary.status_code == 200
    summary = r_summary.json()
    assert summary["total_transactions"] == 32
    assert summary["fraud_transactions"] == 2

    r_metrics = client.get("/api/metrics")
    assert r_metrics.status_code == 200
    assert "precision" in r_metrics.json()
    assert "recall" in r_metrics.json()

    r_dq = client.get("/api/data-quality")
    assert r_dq.status_code == 200
    assert r_dq.json()["status"] == "PASS"


def test_transactions_listing_detail_and_sql_analytics():
    client = TestClient(app)

    r_tx = client.get("/api/transactions?page=1&page_size=10&sort_by=risk_score&sort_dir=desc")
    assert r_tx.status_code == 200
    data = r_tx.json()
    assert data["total"] == 32
    assert len(data["items"]) == 10

    first_id = data["items"][0]["transaction_id"]
    r_detail = client.get(f"/api/transactions/{first_id}")
    assert r_detail.status_code == 200
    detail = r_detail.json()
    assert len(detail["rule_breakdown"]) == 5
    assert "explanation_summary" in detail

    r_missing = client.get("/api/transactions/999999")
    assert r_missing.status_code == 404

    r_patterns = client.get("/api/fraud-patterns")
    assert r_patterns.status_code == 200
    assert "fraud_by_hour" in r_patterns.json()

    r_sql = client.get("/api/sql-analytics")
    assert r_sql.status_code == 200
    assert "top_suspicious_transactions" in r_sql.json()

    r_export = client.get("/api/export?format=powerbi")
    assert r_export.status_code == 200
    assert "actual_status" in r_export.text


def test_upload_validation_rejects_malformed_and_empty_csv():
    client = TestClient(app)

    r_empty = client.post("/api/upload", files={"file": ("empty.csv", b"", "text/csv")})
    assert r_empty.status_code == 400

    r_bad_schema = client.post("/api/upload", files={"file": ("bad.csv", b"col1,col2\n1,2\n", "text/csv")})
    assert r_bad_schema.status_code == 400

    r_non_csv = client.post("/api/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r_non_csv.status_code == 400
