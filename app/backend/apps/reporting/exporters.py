"""Render report (columns, rows) to CSV / JSON / XLSX / PDF."""

import csv
import io

from django.http import HttpResponse, JsonResponse

from .reports import ReportDef

FORMATS = ["csv", "json", "xlsx", "pdf"]


def _cell(value):
    return "" if value is None else str(value)


def _sanitize_csv_cell(value):
    val = _cell(value)
    if val.startswith(("=", "+", "-", "@")):
        return "'" + val
    return val


def export_report(report: ReportDef, rows: list[dict], fmt: str) -> HttpResponse:
    if fmt == "json":
        return JsonResponse(
            {"report": report.key, "name": report.name, "rows": _jsonable(rows)},
        )
    if fmt == "csv":
        return _csv(report, rows)
    if fmt == "xlsx":
        return _xlsx(report, rows)
    if fmt == "pdf":
        return _pdf(report, rows)
    raise ValueError(f"Unsupported format: {fmt}")


def _jsonable(rows):
    out = []
    for row in rows:
        out.append({k: (None if v is None else _maybe_num(v)) for k, v in row.items()})
    return out


def _maybe_num(v):
    from decimal import Decimal

    if isinstance(v, Decimal):
        return str(v)
    return v


def _csv(report: ReportDef, rows: list[dict]) -> HttpResponse:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(report.column_labels)
    for row in rows:
        writer.writerow([_sanitize_csv_cell(row.get(k)) for k in report.column_keys])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{report.key}.csv"'
    return response


def _xlsx(report: ReportDef, rows: list[dict]) -> HttpResponse:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = report.name[:31]
    ws.append(report.column_labels)
    for row in rows:
        ws.append([_cell(row.get(k)) for k in report.column_keys])
    buffer = io.BytesIO()
    wb.save(buffer)
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{report.key}.xlsx"'
    return response


def _pdf(report: ReportDef, rows: list[dict]) -> HttpResponse:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), title=report.name)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"SPIMIS — {report.name}", styles["Title"]), Spacer(1, 12)]

    data = [report.column_labels]
    for row in rows:
        data.append([_cell(row.get(k)) for k in report.column_keys])

    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)

    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{report.key}.pdf"'
    return response
