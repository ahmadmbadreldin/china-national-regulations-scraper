from __future__ import annotations

import hashlib
import html
import re
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .models import Category, Regulation


FIELDS = {
    "title": "f_202321360426",
    "category": "f_202321807875",
    "jurisdiction": "f_202321423473",
    "full_text": "f_202321758948",
    "publication_date": "f_202321915922",
    "issuing_authority": "f_20232151076",
    "department": "f_202328191239",
    "document_number": "f_202344311304",
    "effective_date": "f_2023425676953",
    "revision_date": "f_2023425808265",
    "legal_status": "f_202321136868",
}


def clean_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        value = " ".join(str(item) for item in value if item is not None)
    text = BeautifulSoup(html.unescape(str(value)), "lxml").get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text or None


def _url(value: Any) -> str | None:
    if not value:
        return None
    return urljoin("https://www.gov.cn", str(value).strip())


def _stable_id(item: dict[str, Any], category: Category) -> str:
    for key in ("id", "docId", "documentId", "record_id", "_id"):
        if item.get(key):
            return str(item[key])
    basis = "|".join(str(item.get(key, "")) for key in
                     (FIELDS["title"], FIELDS["publication_date"], "doc_pub_url"))
    return f"{category}-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:24]}"


def parse_record(item: dict[str, Any], category: Category, raw_response_path: str | None = None) -> Regulation:
    title = clean_text(item.get(FIELDS["title"]) or item.get("title"))
    detail = _url(item.get("doc_pub_url") or item.get("url") or item.get("detailUrl"))
    full_text = clean_text(item.get(FIELDS["full_text"]) or item.get("content"))
    document_urls: list[str] = []
    for key in ("appendixUrl", "fileUrl", "downloadUrl", "document_urls"):
        values = item.get(key) or []
        if isinstance(values, str):
            values = [values]
        for value in values:
            absolute = _url(value)
            if absolute and absolute not in document_urls:
                document_urls.append(absolute)
    digest_basis = "|".join(filter(None, (title, full_text, detail)))
    return Regulation(
        record_id=_stable_id(item, category), title=title, category=category,
        issuing_authority=clean_text(item.get(FIELDS["issuing_authority"]) or item.get("f_202355832506")
                                     or item.get("f_202323394765") or item.get(FIELDS["department"])),
        jurisdiction=clean_text(item.get(FIELDS["jurisdiction"])),
        document_number=clean_text(item.get(FIELDS["document_number"])),
        publication_date=clean_text(item.get(FIELDS["publication_date"])),
        effective_date=clean_text(item.get(FIELDS["effective_date"])),
        revision_date=clean_text(item.get(FIELDS["revision_date"])),
        legal_status=clean_text(item.get(FIELDS["legal_status"])), source_url=detail,
        detail_url=detail, document_urls=document_urls, full_text=full_text,
        raw_response_path=raw_response_path,
        content_hash=hashlib.sha256(digest_basis.encode("utf-8")).hexdigest() if digest_basis else None,
    )


def parse_page(payload: dict[str, Any], category: Category, page_no: int,
               raw_response_path: str | None = None) -> tuple[list[Regulation], int, int]:
    try:
        data = payload["result"]["data"]
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid API response: missing result.data") from exc
    result_code = payload.get("resultCode", {})
    if result_code.get("code") and result_code.get("code") not in ("0", 0, "success", 200, "200"):
        raise ValueError(f"API error {result_code.get('code')}: {result_code.get('cnMsg') or result_code.get('enMsg')}")
    items = data.get("list", [])
    pager = data.get("pager", {})
    if not isinstance(items, list):
        raise ValueError("Invalid API response: result.data.list is not a list")
    total = int(pager.get("total", len(items)))
    page_count = int(pager.get("pageCount", (total + max(len(items), 1) - 1) // max(len(items), 1)))
    return [parse_record(item, category, raw_response_path) for item in items], total, page_count


def enrich_from_detail(record: Regulation, html_text: str, detail_url: str) -> Regulation:
    soup = BeautifulSoup(html_text, "lxml")
    article = soup.select_one(".pages_content, .article, #UCAP-CONTENT, .content")
    if article:
        text = article.get_text("\n", strip=True)
        if text and len(text) > len(record.full_text or ""):
            record.full_text = text
            record.content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    for anchor in soup.select("a[href]"):
        href = urljoin(detail_url, anchor.get("href", ""))
        if re.search(r"\.(?:pdf|docx?|txt)(?:$|[?#])", href, re.I) and href not in record.document_urls:
            record.document_urls.append(href)
    return record

