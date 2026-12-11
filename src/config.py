from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


ROOT = Path(__file__).resolve().parents[1]


class SampleConfig(BaseModel):
    departmental_limit: int = Field(default=20, ge=0)
    local_government_limit: int = Field(default=20, ge=0)


class BulkConfig(BaseModel):
    approved: bool = False
    resume: bool = True
    max_records: int | None = Field(default=None, ge=1)


class Settings(BaseModel):
    base_url: str
    api_base_url: str
    api_endpoint: str
    request_timeout: float = Field(default=30, gt=0)
    request_delay_seconds: float = Field(default=2, ge=0)
    max_retries: int = Field(default=3, ge=0)
    concurrency: int = Field(default=1, ge=1)
    page_size: int = Field(default=7, ge=1, le=100)
    user_agent: str = "LVXLAW-Regulations-Research/1.0"
    sample: SampleConfig = SampleConfig()
    bulk: BulkConfig = BulkConfig()


def load_settings(path: Path | None = None) -> Settings:
    config_path = path or ROOT / "config.yaml"
    with config_path.open("r", encoding="utf-8") as handle:
        raw: dict[str, Any] = yaml.safe_load(handle) or {}
    return Settings.model_validate(raw)


def ensure_directories() -> None:
    for relative in (
        "data/raw/api_responses", "data/raw/html", "data/documents/departmental",
        "data/documents/local_government", "data/processed", "data/failed",
        "data/checkpoints", "logs", "reports/investigation", "reports/screenshots",
        "reports/validation", "reports/final",
    ):
        (ROOT / relative).mkdir(parents=True, exist_ok=True)

