from __future__ import annotations

from .models import Regulation


def deduplicate(records: list[Regulation]) -> list[Regulation]:
    result: dict[str, Regulation] = {}
    for record in records:
        existing = result.get(record.record_id)
        if existing is None or existing.extraction_status != "complete":
            result[record.record_id] = record
    return list(result.values())

