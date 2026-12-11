from __future__ import annotations

import sys

from src.config import ROOT, ensure_directories, load_settings
from src.http_client import HttpClient
from src.network_monitor import NetworkMonitor
from src.scraper import Scraper, assert_bulk_approved


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = load_settings(); ensure_directories(); assert_bulk_approved(settings)
    http = HttpClient(settings.request_timeout, settings.request_delay_seconds, settings.max_retries,
                      settings.user_agent, NetworkMonitor(ROOT / "reports/investigation/http_requests.jsonl"))
    try:
        limits = {"departmental": settings.bulk.max_records, "local_government": settings.bulk.max_records}
        records, totals = Scraper(settings, http).scrape(["departmental", "local_government"], limits)
        print(f"Extraction complete: {len(records)} records; current source totals: {totals}")
        return 0
    finally:
        http.close()


if __name__ == "__main__":
    raise SystemExit(main())

