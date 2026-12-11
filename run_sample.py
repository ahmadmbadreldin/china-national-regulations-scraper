from __future__ import annotations

import json
import sys
import time

from src.config import ROOT, ensure_directories, load_settings
from src.http_client import HttpClient
from src.network_monitor import NetworkMonitor
from src.reporter import build_final_report
from src.scraper import Scraper
from src.validator import validate_records, write_document_manifest, write_validation


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = load_settings(); ensure_directories(); started = time.monotonic()
    http = HttpClient(settings.request_timeout, settings.request_delay_seconds, settings.max_retries,
                      settings.user_agent, NetworkMonitor(ROOT / "reports/investigation/http_requests.jsonl"))
    try:
        scraper = Scraper(settings, http)
        records, totals = scraper.scrape(
            ["departmental", "local_government"],
            {"departmental": settings.sample.departmental_limit,
             "local_government": settings.sample.local_government_limit},
        )
        # Enforce the session cap even if existing data was manually added.
        sample = ([item for item in records if item.category == "departmental"][:settings.sample.departmental_limit] +
                  [item for item in records if item.category == "local_government"][:settings.sample.local_government_limit])
        report = validate_records(sample, totals, time.monotonic() - started)
        write_document_manifest(sample, ROOT / "data/processed/document_manifest.jsonl")
        write_validation(report, ROOT / "reports/validation")
        build_final_report(report, {"api_endpoint": settings.api_endpoint, "live_counts": totals})
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    finally:
        http.close()


if __name__ == "__main__":
    raise SystemExit(main())

