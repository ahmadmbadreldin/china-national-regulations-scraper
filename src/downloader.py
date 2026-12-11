from __future__ import annotations

import hashlib
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from .config import ROOT
from .http_client import HttpClient
from .models import Category, DownloadResult


ALLOWED_TYPES = {"application/pdf", "application/msword",
                 "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                 "text/plain", "text/html", "application/octet-stream"}


def sanitize_filename(name: str, fallback: str) -> str:
    name = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", unquote(name)).strip(" .")
    return (name[:180] or fallback)


class Downloader:
    def __init__(self, http: HttpClient):
        self.http = http

    def download(self, url: str, category: Category, record_id: str) -> DownloadResult:
        try:
            response = self.http.request("GET", url, headers={"Referer": "https://www.gov.cn/"})
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            body = response.content
            if not body:
                return DownloadResult(url=url, status="invalid_empty", content_type=content_type)
            if content_type not in ALLOWED_TYPES and not re.search(r"\.(pdf|docx?|txt|html?)$", urlparse(url).path, re.I):
                return DownloadResult(url=url, status="invalid_type", content_type=content_type)
            if body.lstrip().lower().startswith((b"<!doctype html", b"<html")) and not content_type.startswith("text/html"):
                return DownloadResult(url=url, status="invalid_html_error", content_type=content_type)
            digest = hashlib.sha256(body).hexdigest()
            filename = Path(urlparse(url).path).name
            if not filename:
                filename = record_id + (mimetypes.guess_extension(content_type) or ".bin")
            filename = sanitize_filename(filename, f"{record_id}.bin")
            folder = ROOT / "data/documents" / category
            folder.mkdir(parents=True, exist_ok=True)
            destination = folder / f"{record_id}_{digest[:12]}_{filename}"
            if not destination.exists():
                destination.write_bytes(body)
            return DownloadResult(url=url, path=str(destination.relative_to(ROOT)), status="downloaded",
                                  sha256=digest, size=len(body), content_type=content_type)
        except Exception as exc:
            return DownloadResult(url=url, status="failed", error=str(exc))

