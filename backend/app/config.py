"""Application settings and dataset configuration loader."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def resolve_project_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Credit Card Transaction & Fraud Pattern Analysis"
    app_env: str = "development"
    log_level: str = "INFO"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    db_backend: str = "sqlite"
    sqlite_db_path: str = "data/processed/fraud_analytics.db"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "fraud_analytics"
    postgres_user: str = "fraud_user"
    postgres_password: str = ""

    oracle_user: str = ""
    oracle_password: str = ""
    oracle_dsn: str = ""

    dataset_config_path: str = "config/dataset_config.json"
    demo_dataset_path: str = "data/raw/creditcard_demo.csv"
    cleaned_dataset_path: str = "data/processed/cleaned_transactions.csv"
    powerbi_export_path: str = "powerbi/powerbi_export.csv"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_dataset_config(config_path: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    path = resolve_project_path(config_path or settings.dataset_config_path)
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)
