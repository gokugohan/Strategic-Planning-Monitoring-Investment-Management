"""Render report (columns, rows) to CSV / JSON / XLSX / PDF."""

import csv
import io
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal

from django.http import HttpResponse, JsonResponse

from . import references
from .reports import ReportDef
from .words import say

# Columns whose values are fixed words, not text entered by users.
CODED = {"status", "framework", "dimension", "category_label", "stage"}
PREVIEW_ROWS = 20
FORMATS = ["csv", "json", "xlsx", "pdf"]


def _cell(value):
    return "" if value is None else str(value)


def with_columns(report: ReportDef, columns: list[str], title="") -> ReportDef:
    """The report with only the chosen columns, in its own order."""
    chosen = [c for c in report.columns if c[0] in columns]
    return replace(report, columns=chosen or report.columns, name=title or report.name, description=report.description)


def _pdf_cell(value):
    """Readable numbers for print: 45.0000 → 45, 12500000.00 → 12,500,000,
    17273.0017 → 17,273."""
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}".rstrip("0").rstrip(".")
    return _cell(value)


def _sanitize_csv_cell(value):
    """Stop spreadsheet formula injection from text, but keep numbers intact:
    a negative value such as -3.2 must stay a number."""
    if isinstance(value, int | float | Decimal) and not isinstance(value, bool):
        return str(value)
    val = _cell(value)
    if val.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + val
    return val


def _xlsx_cell(value):
    """Numbers as numbers, so they can be summed; text guarded like CSV."""
    if isinstance(value, date):
        return value
    if isinstance(value, int | float) and not isinstance(value, bool):
        return value
    if isinstance(value, Decimal):
        return float(value)
    return None if value is None else _sanitize_csv_cell(value)


def export_report(
    report: ReportDef, rows: list[dict], fmt: str, user=None, subtitle="", sources=()
) -> HttpResponse:
    """``sources``: the documents behind its official figures, for Excel and PDF."""
    if fmt == "json":
        return JsonResponse(
            {
                "report": report.key,
                "name": report.name,
                "filters": subtitle,
                "rows": _jsonable(rows, report.column_keys),
            },
        )
    rows = [{k: say(v) if k in CODED else v for k, v in row.items()} for row in rows]
    if fmt == "csv":
        return _csv(report, rows)
    if fmt == "xlsx":
        return _xlsx(report, rows, sources)
    if fmt == "pdf":
        return _pdf(report, rows, user, subtitle, sources)
    raise ValueError(f"Unsupported format: {fmt}")


def preview(name, headings, rows) -> dict:
    """The first rows as they would be printed, and how many there are."""
    return {
        "title": say(name),
        "headings": [say(h) for h in headings],
        "rows": [[_pdf_cell(v) for v in row] for row in rows[:PREVIEW_ROWS]],
        "count": len(rows),
    }


def _jsonable(rows, keys):
    out = []
    for row in rows:
        out.append({k: (None if v is None else _maybe_num(v)) for k, v in row.items() if k in keys})
    return out


def _maybe_num(v):
    from decimal import Decimal

    if isinstance(v, Decimal):
        return str(v)
    return v


def _csv(report: ReportDef, rows: list[dict]) -> HttpResponse:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([say(label) for label in report.column_labels])
    for row in rows:
        writer.writerow([_sanitize_csv_cell(row.get(k)) for k in report.column_keys])
    # The byte-order mark lets Excel read accented names (Liquiçá) correctly.
    response = HttpResponse("\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{report.key}.csv"'
    return response


def _xlsx(report: ReportDef, rows: list[dict], sources) -> HttpResponse:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = re.sub(r"[\[\]:*?/\\]", " ", say(report.name))[:31]
    ws.append([say(label) for label in report.column_labels])
    for row in rows:
        ws.append([_xlsx_cell(row.get(k)) for k in report.column_keys])
    references.in_workbook(wb, sources)
    buffer = io.BytesIO()
    wb.save(buffer)
    return xlsx_response(buffer.getvalue(), f"{report.key}.xlsx")


def xlsx_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _pdf(report: ReportDef, rows: list[dict], user, subtitle, sources) -> HttpResponse:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.platypus import Spacer

    from .filters import sentence
    from .pdf import build, fit_widths, para, table

    width = landscape(A4)[0] - 36 * mm
    numeric = {
        i
        for i, k in enumerate(report.column_keys)
        if any(isinstance(r.get(k), int | float | Decimal) for r in rows)
    }
    cells = [[_pdf_cell(r.get(k)) for k in report.column_keys] for r in rows]
    story = [
        para(say(report.name), "title"),
        para(sentence(subtitle) if subtitle else say(report.description), "muted"),
        Spacer(1, 8),
        (
            table(
                report.column_labels,
                cells,
                fit_widths([say(label) for label in report.column_labels], cells, width),
                right=numeric,
            )
            if rows
            else para(say("No data matches these filters."))
        ),
        *references.in_pdf(sources, width),
    ]
    content, filename = build(say(report.name), user, story, f"{report.key}.pdf", wide=True)
    return pdf_response(content, filename)


def pdf_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
