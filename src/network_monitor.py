from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class NetworkMonitor:
    def __init__(self, path: Path):
        self.path = path

    def record(self, method: str, url: str, status: int, elapsed: float, extra: dict[str, Any] | None = None) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        event = {"at": datetime.now(timezone.utc).isoformat(), "method": method, "url": url,
                 "status": status, "elapsed_seconds": elapsed, **(extra or {})}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")

