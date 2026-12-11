from __future__ import annotations


def pages_for_limit(limit: int | None, page_size: int, total: int) -> int:
    wanted = total if limit is None else min(limit, total)
    return (wanted + page_size - 1) // page_size


def is_repeated_page(current_ids: list[str], previous_ids: set[tuple[str, ...]]) -> bool:
    signature = tuple(current_ids)
    if signature in previous_ids:
        return True
    previous_ids.add(signature)
    return False

