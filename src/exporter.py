from __future__ import annotations

import csv
import json
import os
from pathlib import Path

from .models import Regulation


FIELDNAMES = list(Regulation.model_fields)


def _atomic_text(path: Path, content: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(content, encoding=encoding)
    os.replace(temp, path)


def export_records(records: list[Regulation], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = [record.model_dump(mode="json") for record in records]
    _atomic_text(output_dir / "regulations.json", json.dumps(rows, ensure_ascii=False, indent=2))
    _atomic_text(output_dir / "regulations.jsonl", "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    for name, selected in (
        ("regulations.csv", rows),
        ("departmental_regulations.csv", [row for row in rows if row["category"] == "departmental"]),
        ("local_government_regulations.csv", [row for row in rows if row["category"] == "local_government"]),
    ):
        temp = output_dir / (name + ".tmp")
        with temp.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            for row in selected:
                normalized = {key: json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
                              for key, value in row.items()}
                writer.writerow(normalized)
        os.replace(temp, output_dir / name)


def load_existing(path: Path) -> list[Regulation]:
    if not path.exists():
        return []
    return [Regulation.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]

