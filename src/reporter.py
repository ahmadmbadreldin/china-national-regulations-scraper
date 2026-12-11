from __future__ import annotations

import html
import json
from pathlib import Path

from .config import ROOT


def build_final_report(validation: dict, investigation: dict | None = None, tests: str = "") -> Path:
    investigation = investigation or {}
    sections = {
        "Executive summary": "A bulk-ready, checkpointed scraper was built. Only the capped sample was executed; full extraction was not run.",
        "Website investigation": json.dumps(investigation, ensure_ascii=False, indent=2),
        "API findings": "POST Athena endpoint; JSON body; RSA-encrypted public caller headers; pageNo/pageSize pagination; category field f_202321807875.",
        "Authentication": "No user login or private credential. The public site encrypts its embedded application name/key for each request.",
        "Sample results": json.dumps(validation, ensure_ascii=False, indent=2),
        "Tests": tests,
        "Full extraction readiness": "Implemented but disabled by bulk.approved: false. Sample checkpoints record partial-page state and full mode revisits/deduplicates pages.",
        "Limitations": "Live success depends on continued public availability and unchanged site schema. Counts are dynamic.",
    }
    content = "".join(f"<section><h2>{html.escape(title)}</h2><pre>{html.escape(body)}</pre></section>"
                      for title, body in sections.items())
    output = ROOT / "reports/final/LVXLAW_National_Regulations_Extraction_Report.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(f"<!doctype html><html lang='en'><meta charset='utf-8'><title>LVXLAW Extraction Report</title><style>body{{font:15px Arial;max-width:1100px;margin:40px auto;color:#18202a}}h1{{color:#153a67}}section{{border-top:1px solid #ddd;padding:15px 0}}pre{{white-space:pre-wrap;background:#f7f8fa;padding:12px}}</style><h1>LVXLAW National Regulations Extraction Report</h1><p><b>Company:</b> LVXLAW<br><b>Prepared by:</b> Ahmad Badr<br><b>Role:</b> Data Engineer</p>{content}</html>", encoding="utf-8")
    return output

