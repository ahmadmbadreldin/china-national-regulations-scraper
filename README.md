# LVXLAW — China National Regulations Scraper

Bulk-ready, conservative scraper for the Chinese Government's National Regulations Database (国家规章库), covering 部门规章 and 地方政府规章. The implementation preserves Chinese text, raw responses and detail HTML, supports restart-safe checkpoints, and downloads linked PDF/DOC/DOCX/TXT documents when present.

> This repository does **not** contain a completed bulk extraction. Bulk mode is disabled by default and was not executed during development.

## Architecture and verified mechanism

The public page sends JSON `POST` requests to the Athena endpoint configured in `config.yaml`. Category is a `TERM` search over field `f_202321807875`; pagination uses `pageNo` and `pageSize`; totals are returned under `result.data.pager`. The site requires `athenaAppKey` and `athenaAppName` request headers. They are freshly RSA-encrypted from public application values embedded in the site's JavaScript; no login, cookie, private key, CAPTCHA bypass, or user credential is used.

The engine is sequential by default, waits two seconds between requests, handles 429/`Retry-After`, retries transient errors, stops on access denial, writes each raw page, exports incrementally, and records processed identifiers plus partial-page state. Full mode deliberately revisits pages and deduplicates stable IDs so a sample ending midway through a page cannot cause skipped records.

## Setup

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Linux/macOS:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
```

## Commands

```powershell
.\.venv\Scripts\python.exe main.py investigate
.\.venv\Scripts\python.exe main.py test-api
.\.venv\Scripts\python.exe main.py test-pagination
.\.venv\Scripts\python.exe main.py scrape --category departmental --limit 20
.\.venv\Scripts\python.exe main.py scrape --category local_government --limit 20
.\.venv\Scripts\python.exe main.py validate
.\.venv\Scripts\python.exe main.py report
.\.venv\Scripts\python.exe run_sample.py
```

The generic `scrape` CLI always requires a safety limit. It cannot start unlimited extraction.

## Authorized full extraction and resume

Obtain authorization, then change only `bulk.approved` to `true` in `config.yaml`. Leave `bulk.resume: true`. Start or resume with the same command:

```powershell
.\.venv\Scripts\python.exe run_full.py
```

Full mode reloads the sample data and checkpoints, revisits partially processed pages, skips already extracted IDs and duplicate documents, and continues to current source exhaustion. Set `bulk.approved` back to `false` after the authorized run.

## Outputs

- `data/raw/api_responses/`: original UTF-8 JSON pages.
- `data/raw/html/`: detail-page HTML.
- `data/documents/{departmental,local_government}/`: validated linked documents.
- `data/processed/regulations.{json,jsonl,csv}` and category CSVs (CSV uses UTF-8 BOM).
- `data/checkpoints/`: atomic restart state, including partial pages.
- `reports/investigation/`: sanitized request logs and API evidence.
- `reports/validation/`: JSON, CSV and HTML quality reports.
- `reports/final/LVXLAW_National_Regulations_Extraction_Report.html`.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests are mocked and include parsing, encoding, pagination, deduplication, checkpoint recovery, document validation, exports, sample caps, bulk approval, partial-page reconciliation, and a simulated dataset above 10,000 records. Mocked tests prove workflow behavior, not future live bulk success.

## Troubleshooting and limitations

- `athena_01509`: caller headers are missing; use `ApiClient`, not a hand-written request.
- 401/403/CAPTCHA: stop. Do not bypass; capture the response and document the blocker.
- 429: the client honors `Retry-After` and backs off. Increase `request_delay_seconds` if needed.
- Site fields and counts are dynamic. Never substitute the historical 10,517 total.
- Detail pages do not always expose original file attachments or all requested metadata. Missing values remain null.
- Headless Playwright depends on a working Chromium installation and network route.

Attribution: LVXLAW · Prepared by Ahmad Badr · Data Engineer.

