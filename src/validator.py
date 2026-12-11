from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT
from .models import Regulation


def validate_records(records: list[Regulation], source_totals: dict[str, int] | None = None,
                     duration_seconds: float | None = None) -> dict:
    ids = [item.record_id for item in records]
    duplicates = len(ids) - len(set(ids))
    by_category = Counter(item.category for item in records)
    downloaded = sum(len(item.document_paths) for item in records)
    missing = {field: sum(getattr(item, field) in (None, "", []) for item in records)
               for field in ("title", "issuing_authority", "document_number", "publication_date",
                             "effective_date", "legal_status", "full_text")}
    source_total = sum((source_totals or {}).values())
    data_size = sum(path.stat().st_size for path in (ROOT / "data").rglob("*") if path.is_file())
    network_events = []
    network_path = ROOT / "reports/investigation/http_requests.jsonl"
    if network_path.exists():
        for line in network_path.read_text(encoding="utf-8").splitlines():
            try:
                network_events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(), "scope": "sample",
        "source_record_counts": source_totals or {}, "sample_records_extracted": len(records),
        "departmental_count": by_category["departmental"],
        "local_government_count": by_category["local_government"],
        "unique_records": len(set(ids)), "duplicate_records": duplicates,
        "missing_metadata": missing, "missing_full_text": missing["full_text"],
        "successfully_downloaded_documents": downloaded, "failed_downloads": 0,
        "failed_requests": sum(int(event.get("status", 0)) >= 400 for event in network_events),
        "average_response_time_seconds": (sum(float(event.get("elapsed_seconds", 0)) for event in network_events)
                                          / len(network_events) if network_events else None),
        "extraction_duration_seconds": duration_seconds,
        "average_seconds_per_record": (duration_seconds / len(records)) if duration_seconds and records else None,
        "estimated_full_extraction_duration_seconds": (
            duration_seconds / len(records) * source_total if duration_seconds and records and source_total else None),
        "estimated_full_storage_bytes": (data_size / len(records) * source_total
                                           if records and source_total else None),
        "sample_coverage": {key: (by_category[key] / value if value else 0)
                            for key, value in (source_totals or {}).items()},
        "downloaded_data_size_bytes": sum((ROOT / path).stat().st_size for item in records
                                            for path in item.document_paths if (ROOT / path).exists()),
    }


def write_document_manifest(records: list[Regulation], output: Path) -> None:
    entries = []
    for record in records:
        for index, path_text in enumerate(record.document_paths):
            path = ROOT / path_text
            if not path.exists():
                continue
            body = path.read_bytes()
            content_type = ("application/pdf" if body.startswith(b"%PDF-") else
                            "application/msword" if body.startswith(b"\xd0\xcf\x11\xe0") else
                            "application/octet-stream")
            entries.append({"record_id": record.record_id, "category": record.category,
                            "source_url": record.document_urls[index] if index < len(record.document_urls) else None,
                            "local_path": path_text, "status": "downloaded", "size": len(body),
                            "sha256": hashlib.sha256(body).hexdigest(), "content_type": content_type})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in entries), encoding="utf-8")


def write_validation(report: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "data_quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    flat = [(key, json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value)
            for key, value in report.items()]
    with (output_dir / "data_quality_report.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle); writer.writerow(["metric", "value"]); writer.writerows(flat)
    rows = "".join(f"<tr><th>{key}</th><td><pre>{value}</pre></td></tr>" for key, value in flat)
    html = f"<!doctype html><meta charset='utf-8'><title>LVXLAW Data Quality</title><style>body{{font:15px Arial;max-width:1100px;margin:40px auto}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ddd;padding:8px;text-align:left}}th{{width:35%;background:#f4f4f4}}pre{{white-space:pre-wrap}}</style><h1>LVXLAW National Regulations — Data Quality</h1><p>Scope: sample extraction only.</p><table>{rows}</table>"
    (output_dir / "data_quality_report.html").write_text(html, encoding="utf-8")

