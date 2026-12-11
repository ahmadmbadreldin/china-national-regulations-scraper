from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from src.authentication import caller_headers
from src.checkpoint import CheckpointStore
from src.config import BulkConfig, Settings
from src.deduplication import deduplicate
from src.downloader import Downloader, sanitize_filename
from src.exporter import export_records, load_existing
from src.models import Regulation
from src.pagination import is_repeated_page, pages_for_limit
from src.parser import clean_text, enrich_from_detail, parse_page, parse_record
from src.scraper import assert_bulk_approved
from src.validator import validate_records


FIXTURE = Path(__file__).parent / "fixtures/api_page.json"


def settings(approved: bool = False) -> Settings:
    return Settings(base_url="https://example.test", api_base_url="https://api.test",
                    api_endpoint="/query", bulk=BulkConfig(approved=approved))


def test_public_headers_are_generated_and_not_plaintext():
    first, second = caller_headers(), caller_headers()
    assert set(first) == {"athenaAppKey", "athenaAppName"}
    assert "f8f49" not in first["athenaAppKey"]
    assert first["athenaAppKey"] != second["athenaAppKey"]


def test_parse_realistic_api_fixture_and_chinese():
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    records, total, page_count = parse_page(payload, "departmental", 1, "raw.json")
    assert total == 21 and page_count == 3 and len(records) == 1
    assert records[0].title == "测试规章"
    assert "中文内容" in records[0].full_text
    assert records[0].raw_response_path == "raw.json"


@pytest.mark.parametrize("payload", [{}, {"result": {}}, {"result": {"data": {"list": {}}}}])
def test_invalid_responses(payload):
    with pytest.raises(ValueError):
        parse_page(payload, "departmental", 1)


def test_api_error_is_not_treated_as_success():
    payload = {"result": {"data": {"list": [], "pager": {}}},
               "resultCode": {"code": "athena_01509", "cnMsg": "缺失参数"}}
    with pytest.raises(ValueError, match="athena_01509"):
        parse_page(payload, "departmental", 1)


def test_live_success_code_200_is_accepted():
    payload = {"result": {"data": {"list": [], "pager": {"total": 0, "pageCount": 0}}},
               "resultCode": {"code": 200, "cnMsg": True}}
    records, total, pages = parse_page(payload, "departmental", 1)
    assert records == [] and total == 0 and pages == 0


def test_missing_fields_stay_none_and_id_is_stable():
    a = parse_record({"f_202321360426": "标题"}, "local_government")
    b = parse_record({"f_202321360426": "标题"}, "local_government")
    assert a.record_id == b.record_id and a.document_number is None


def test_html_cleaning_and_detail_enrichment():
    assert clean_text("<p>中国&nbsp;法规</p>") == "中国 法规"
    record = Regulation(record_id="1", category="departmental")
    html = "<div class='pages_content'>完整法规正文</div><a href='/x/a.pdf'>附件</a>"
    result = enrich_from_detail(record, html, "https://www.gov.cn/detail")
    assert result.full_text == "完整法规正文"
    assert result.document_urls == ["https://www.gov.cn/x/a.pdf"]


def test_pagination_and_repeated_page_detection():
    assert pages_for_limit(20, 7, 2669) == 3
    assert pages_for_limit(None, 7, 10_517) == 1503
    seen: set[tuple[str, ...]] = set()
    assert not is_repeated_page(["1", "2"], seen)
    assert is_repeated_page(["1", "2"], seen)


def test_large_dataset_interruption_resume_no_loss_or_duplicates():
    source = [Regulation(record_id=str(i), category="departmental") for i in range(10_517)]
    sample = source[:20]
    resumed = deduplicate(sample + source)  # full mode revisits the partial first pages
    assert len(resumed) == 10_517
    assert {item.record_id for item in resumed} == {str(i) for i in range(10_517)}


def test_deduplication_prefers_complete():
    incomplete = Regulation(record_id="x", category="departmental", extraction_status="metadata_only")
    complete = Regulation(record_id="x", category="departmental", extraction_status="complete", full_text="正文")
    assert deduplicate([incomplete, complete])[0].full_text == "正文"


def test_checkpoint_atomic_recovery(tmp_path):
    store = CheckpointStore(tmp_path / "checkpoint.json")
    store.save({"last_page_visited": 3, "partial_page": True, "processed_ids_on_page": ["a"]})
    assert store.load()["partial_page"] is True
    assert not (tmp_path / "checkpoint.json.tmp").exists()


def test_export_roundtrip_utf8_and_category_files(tmp_path):
    records = [Regulation(record_id="1", category="departmental", title="中文标题"),
               Regulation(record_id="2", category="local_government", title="地方规章")]
    export_records(records, tmp_path)
    loaded = load_existing(tmp_path / "regulations.json")
    assert [item.title for item in loaded] == ["中文标题", "地方规章"]
    assert (tmp_path / "regulations.csv").read_bytes().startswith(b"\xef\xbb\xbf")
    assert (tmp_path / "departmental_regulations.csv").exists()


class FakeHttp:
    def __init__(self, response): self.response = response; self.calls = 0
    def request(self, *args, **kwargs): self.calls += 1; return self.response


def response(body: bytes, content_type: str) -> httpx.Response:
    return httpx.Response(200, content=body, headers={"Content-Type": content_type},
                          request=httpx.Request("GET", "https://example.test/a"))


def test_document_download_and_duplicate_prevention(tmp_path, monkeypatch):
    import src.downloader as module
    monkeypatch.setattr(module, "ROOT", tmp_path)
    fake = FakeHttp(response(b"%PDF-1.7 valid", "application/pdf"))
    downloader = Downloader(fake)
    first = downloader.download("https://example.test/a.pdf", "departmental", "r1")
    second = downloader.download("https://example.test/a.pdf", "departmental", "r1")
    assert first.status == second.status == "downloaded"
    assert first.path == second.path
    assert len(list((tmp_path / "data/documents/departmental").iterdir())) == 1


def test_invalid_html_disguised_as_pdf(tmp_path, monkeypatch):
    import src.downloader as module
    monkeypatch.setattr(module, "ROOT", tmp_path)
    result = Downloader(FakeHttp(response(b"<html>Error</html>", "application/pdf"))).download(
        "https://example.test/a.pdf", "departmental", "r1")
    assert result.status == "invalid_html_error"


def test_filename_sanitization():
    assert sanitize_filename('a<b>:c?.pdf', 'x') == "a_b__c_.pdf"


def test_bulk_approval_enforcement():
    with pytest.raises(PermissionError):
        assert_bulk_approved(settings(False))
    assert_bulk_approved(settings(True))


def test_sample_limit_accounting_and_validation():
    records = [Regulation(record_id=f"d{i}", category="departmental") for i in range(20)] + [
        Regulation(record_id=f"l{i}", category="local_government") for i in range(20)]
    report = validate_records(records, {"departmental": 2669, "local_government": 7848})
    assert report["sample_records_extracted"] == 40
    assert report["unique_records"] == 40
    assert report["departmental_count"] == report["local_government_count"] == 20

