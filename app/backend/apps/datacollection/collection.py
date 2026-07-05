"""Helpers for bulk import (xlsx/csv) and template generation (Spec §8.6)."""

import csv
import io

from openpyxl import Workbook, load_workbook

TEMPLATE_COLUMNS = [
    "indicator_code",
    "period_year",
    "period_quarter",
    "dimension",
    "category",
    "value",
]


def to_int(raw):
    """Coerce a cell to int, or None if blank/unparseable."""
    if raw is None or raw == "":
        return None
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return None


def build_template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "indicator_values"
    ws.append(TEMPLATE_COLUMNS)
    # An example row to illustrate the expected format.
    ws.append(["IND-GDP-GROWTH", 2025, "", "", "", 3.2])
    ws.append(["IND-PHC-COVERAGE", 2025, "", "sex", "female", 70.0])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def parse_upload(uploaded) -> list[dict]:
    """Parse an uploaded .csv or .xlsx into a list of row dicts keyed by header."""
    name = (getattr(uploaded, "name", "") or "").lower()
    if name.endswith(".csv"):
        return _parse_csv(uploaded)
    return _parse_xlsx(uploaded)


def _parse_csv(uploaded) -> list[dict]:
    text = uploaded.read().decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def _parse_xlsx(uploaded) -> list[dict]:
    wb = load_workbook(uploaded, read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    try:
        header = [str(h).strip() if h is not None else "" for h in next(rows)]
    except StopIteration:
        return []
    out = []
    for raw in rows:
        if raw is None or all(cell is None for cell in raw):
            continue
        out.append({header[i]: raw[i] for i in range(min(len(header), len(raw)))})
    return out
