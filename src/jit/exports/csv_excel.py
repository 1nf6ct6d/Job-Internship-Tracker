import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook


EXPORT_COLUMNS = [
    "id",
    "source",
    "external_id",
    "title",
    "company",
    "url",
    "location",
    "published_at",
    "first_seen_at",
]


def build_export_basename(prefix: str = "vacancies_export") -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{ts}"


def export_to_csv(rows: list[dict[str, Any]], output_path: str) -> str:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=EXPORT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col) for col in EXPORT_COLUMNS})
    return str(path)


def export_to_excel(rows: list[dict[str, Any]], output_path: str) -> str:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "vacancies"
    ws.append(EXPORT_COLUMNS)
    for row in rows:
        ws.append([row.get(col) for col in EXPORT_COLUMNS])
    wb.save(path)
    return str(path)

