from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from .authentication import caller_headers
from .config import ROOT, Settings
from .http_client import HttpClient
from .models import Category, PageResult
from .parser import parse_page


RESULT_FIELDS = [
    "f_202355832506", "f_20232124962", "f_202321124775", "f_202321159816",
    "f_202321360426", "f_202321423473", "f_202321758948", "f_202321807875",
    "f_202321864401", "f_202321915922", "f_202323394765", "f_202328191239",
    "f_202344311304", "f_2023425676953", "f_2023425808265", "f_202321136868",
    "f_20232380533", "f_20232151076", "doc_pub_url",
]
CATEGORY_SOURCE = {"departmental": "部门规章", "local_government": "地方政府规章"}


class ApiClient:
    def __init__(self, settings: Settings, http: HttpClient):
        self.settings, self.http = settings, http

    def payload(self, category: Category, page_no: int, page_size: int | None = None) -> dict[str, Any]:
        return {
            "code": "18258ab0ac9", "preference": str(uuid.uuid4()),
            "searchFields": [{"fieldName": "f_202321807875", "searchWord": CATEGORY_SOURCE[category],
                              "searchType": "TERM", "withHighLight": True}],
            "sorts": [{"sortField": "f_202321915922", "sortOrder": "DESC"}],
            "resultFields": RESULT_FIELDS, "trackTotalHits": "true", "granularity": "ALL",
            "orderByFields": [], "tableName": "t_1860c735d31",
            "pageSize": page_size or self.settings.page_size, "pageNo": page_no,
        }

    def fetch_page(self, category: Category, page_no: int, save_raw: bool = True,
                   page_size: int | None = None) -> PageResult:
        url = self.settings.api_base_url.rstrip("/") + self.settings.api_endpoint
        headers = {"Content-Type": "application/json;charset=utf-8", "Origin": "https://www.gov.cn",
                   "Referer": self.settings.base_url, **caller_headers()}
        response = self.http.request("POST", url, headers=headers, json=self.payload(category, page_no, page_size))
        # The live endpoint currently omits a charset and httpx may otherwise
        # guess a Western encoding. The API body is verified UTF-8 JSON.
        payload = json.loads(response.content.decode("utf-8"))
        raw_path: Path | None = None
        if save_raw:
            raw_path = ROOT / "data/raw/api_responses" / f"{category}_page_{page_no:05d}.json"
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            raw_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        records, total, page_count = parse_page(payload, category, page_no,
                                                str(raw_path.relative_to(ROOT)) if raw_path else None)
        return PageResult(category=category, page_no=page_no, page_size=page_size or self.settings.page_size,
                          total=total, page_count=page_count, records=records, raw=payload)

