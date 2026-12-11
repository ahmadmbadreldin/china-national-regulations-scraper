from __future__ import annotations

import json
from pathlib import Path

from .api_client import ApiClient
from .checkpoint import CheckpointStore
from .config import ROOT, Settings
from .deduplication import deduplicate
from .downloader import Downloader
from .exporter import export_records, load_existing
from .http_client import HttpClient
from .models import Category, Regulation
from .pagination import is_repeated_page
from .parser import enrich_from_detail


class Scraper:
    def __init__(self, settings: Settings, http: HttpClient):
        self.settings, self.http = settings, http
        self.api, self.downloader = ApiClient(settings, http), Downloader(http)

    def scrape_category(self, category: Category, limit: int | None, download_documents: bool = True,
                        enrich_details: bool = True) -> tuple[list[Regulation], int]:
        checkpoint = CheckpointStore(ROOT / "data/checkpoints" / f"{category}.json")
        existing = load_existing(ROOT / "data/processed/regulations.json")
        selected = [item for item in existing if item.category == category]
        selected_by_id = {item.record_id: item for item in selected}
        seen_pages: set[tuple[str, ...]] = set()
        page_no, total = 1, 0
        while limit is None or len(selected_by_id) < limit:
            page = self.api.fetch_page(category, page_no)
            total = page.total
            ids = [item.record_id for item in page.records]
            if not ids or is_repeated_page(ids, seen_pages):
                break
            for record in page.records:
                if record.record_id in selected_by_id:
                    continue
                if limit is not None and len(selected_by_id) >= limit:
                    break
                if enrich_details and record.detail_url:
                    try:
                        response = self.http.request("GET", record.detail_url)
                        html_path = ROOT / "data/raw/html" / f"{record.record_id}.html"
                        html_path.write_text(response.text, encoding="utf-8")
                        record = enrich_from_detail(record, response.text, record.detail_url)
                    except Exception:
                        record.extraction_status = "metadata_only"
                if download_documents:
                    for url in record.document_urls:
                        result = self.downloader.download(url, category, record.record_id)
                        if result.path and result.path not in record.document_paths:
                            record.document_paths.append(result.path)
                record.extraction_status = "complete" if record.full_text else "metadata_only"
                selected_by_id[record.record_id] = record
                merged = deduplicate([item for item in existing if item.category != category] + list(selected_by_id.values()))
                export_records(merged, ROOT / "data/processed")
                checkpoint.save({"category": category, "last_page_visited": page_no,
                                 "processed_ids_on_page": ids, "record_ids": list(selected_by_id),
                                 "partial_page": limit is not None and len(selected_by_id) >= limit,
                                 "source_total": total})
            if page_no >= page.page_count:
                break
            page_no += 1
        return list(selected_by_id.values())[:limit] if limit is not None else list(selected_by_id.values()), total

    def scrape(self, categories: list[Category], limits: dict[Category, int | None],
               download_documents: bool = True) -> tuple[list[Regulation], dict[str, int]]:
        totals: dict[str, int] = {}
        all_records = load_existing(ROOT / "data/processed/regulations.json")
        for category in categories:
            records, total = self.scrape_category(category, limits[category], download_documents)
            totals[category] = total
            others = [item for item in all_records if item.category != category]
            all_records = deduplicate(others + records)
        export_records(all_records, ROOT / "data/processed")
        failed = ROOT / "data/failed/failed_records.jsonl"
        failed.parent.mkdir(parents=True, exist_ok=True)
        failed.touch(exist_ok=True)
        return all_records, totals


def assert_bulk_approved(settings: Settings) -> None:
    if not settings.bulk.approved:
        raise PermissionError("Bulk extraction is disabled. Set bulk.approved: true in config.yaml only after authorization.")

