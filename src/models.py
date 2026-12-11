from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


Category = Literal["departmental", "local_government"]


class Regulation(BaseModel):
    record_id: str
    title: str | None = None
    category: Category
    issuing_authority: str | None = None
    jurisdiction: str | None = None
    document_number: str | None = None
    publication_date: str | None = None
    effective_date: str | None = None
    revision_date: str | None = None
    legal_status: str | None = None
    source_url: str | None = None
    detail_url: str | None = None
    document_urls: list[str] = Field(default_factory=list)
    document_paths: list[str] = Field(default_factory=list)
    full_text: str | None = None
    raw_response_path: str | None = None
    content_hash: str | None = None
    scraped_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    extraction_status: str = "metadata_extracted"


class PageResult(BaseModel):
    category: Category
    page_no: int
    page_size: int
    total: int
    page_count: int
    records: list[Regulation]
    raw: dict[str, Any]


class DownloadResult(BaseModel):
    url: str
    path: str | None = None
    status: str
    sha256: str | None = None
    size: int = 0
    content_type: str | None = None
    error: str | None = None

