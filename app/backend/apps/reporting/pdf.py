"""Shared PDF layout for SPIMIS exports: fonts, styles, page header and footer,
tables and a simple trend chart (ReportLab)."""

import io
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, Line, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from .words import say

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
INK = colors.HexColor("#1e293b")
MUTED = colors.HexColor("#64748b")
RULE = colors.HexColor("#cbd5e1")
SERIES = colors.HexColor("#257de0")
HEAD_BG = colors.HexColor("#f1f5f9")


def _fonts() -> tuple[str, str]:
    """DejaVu covers Tetum, Portuguese and symbols such as → and ≥; the PDF
    base font Helvetica does not. Helvetica only when DejaVu is missing."""
    regular, bold = FONT_DIR / "DejaVuSans.ttf", FONT_DIR / "DejaVuSans-Bold.ttf"
    if not (regular.exists() and bold.exists()):
        return "Helvetica", "Helvetica-Bold"
    if "SPIMIS" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("SPIMIS", str(regular)))
        pdfmetrics.registerFont(TTFont("SPIMIS-Bold", str(bold)))
        pdfmetrics.registerFontFamily("SPIMIS", normal="SPIMIS", bold="SPIMIS-Bold")
    return "SPIMIS", "SPIMIS-Bold"


FONT, BOLD = _fonts()


def _styles():
    base = getSampleStyleSheet()
    body = ParagraphStyle(
        "body", parent=base["Normal"], fontName=FONT, fontSize=9, leading=12, textColor=INK
    )
    return {
        "title": ParagraphStyle(
            "t", parent=body, fontName=BOLD, fontSize=16, leading=20, spaceAfter=4
        ),
        "h2": ParagraphStyle(
            "h2", parent=body, fontName=BOLD, fontSize=12, leading=15, spaceBefore=10, spaceAfter=4
        ),
        "h3": ParagraphStyle(
            "h3", parent=body, fontName=BOLD, fontSize=10, leading=13, spaceBefore=8, spaceAfter=3
        ),
        "body": body,
        "muted": ParagraphStyle("m", parent=body, textColor=MUTED, fontSize=8, leading=10),
        "cell": ParagraphStyle("c", parent=body, fontSize=8, leading=10),
        "cell_right": ParagraphStyle("cr", parent=body, fontSize=8, leading=10, alignment=TA_RIGHT),
        "head": ParagraphStyle("h", parent=body, fontName=BOLD, fontSize=8, leading=10),
        "head_right": ParagraphStyle(
            "hr", parent=body, fontName=BOLD, fontSize=8, leading=10, alignment=TA_RIGHT
        ),
    }


STYLES = _styles()


def para(text, style="body") -> Paragraph:
    """A paragraph of plain text; markup characters in data are escaped."""
    return Paragraph(escape("" if text is None else str(text)), STYLES[style])


def link(address: str) -> Paragraph:
    """A web address to click, for a table cell."""
    return Paragraph(f'<a href="{escape(address, {chr(34): "&quot;"})}">{escape(address)}</a>', STYLES["cell"])


def fit_widths(header: list[str], rows: list[list], total: float) -> list[float]:
    """Column widths measured in the table font. Every column is at least as
    wide as its longest word, so nothing breaks mid-word; the room left goes
    to the columns whose text would otherwise wrap the most (names, titles)."""
    pad = 13  # cell padding, both sides

    def width(text, font=FONT):
        return stringWidth(str(text), font, 8)

    floors, wants = [], []
    for i, head in enumerate(header):
        texts = [str(r[i]) for r in rows if r[i] not in (None, "")]
        words = [w for t in texts for w in t.split()]
        floor = max([width(w, BOLD) for w in head.split()] + [width(w) for w in words] + [12])
        floors.append(min(floor, 120) + pad)
        wants.append(max([width(t) for t in texts] + [width(head, BOLD)]) + pad)
    if sum(floors) >= total:
        return [f * total / sum(floors) for f in floors]
    if sum(wants) <= total:
        return [w + (total - sum(wants)) * w / sum(wants) for w in wants]
    # Shrink only the columns that want more than their floor, in proportion.
    spare = total - sum(floors)
    extra = [w - f for w, f in zip(wants, floors, strict=True)]
    return [f + spare * e / sum(extra) for f, e in zip(floors, extra, strict=True)]


def table(header: list[str], rows: list[list], widths=None, right: set[int] = frozenset()) -> Table:
    """A table whose cells wrap, with translated headings; columns in ``right`` are right-aligned."""

    def cell(value, i, head=False):
        if isinstance(value, Paragraph):
            return value
        style = ("head" if head else "cell") + ("_right" if i in right else "")
        return para(value, style)

    data = [[cell(say(h), i, True) for i, h in enumerate(header)]]
    data += [[cell(v, i) for i, v in enumerate(row)] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, RULE),
                ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def trend_chart(
    points: list[tuple[float, float]],
    labels: dict[float, str],
    baseline=None,
    target=None,
    width=170 * mm,
    height=55 * mm,
) -> Drawing:
    """Values over time (x = position in years), with dashed baseline and
    target lines, each named at its right end."""
    drawing = Drawing(width, height)
    plot = LinePlot()
    plot.x, plot.y = 38, 18
    plot.width, plot.height = width - 110, height - 30
    plot.data = [points]
    plot.lines[0].strokeColor = SERIES
    plot.lines[0].strokeWidth = 2
    plot.lines[0].symbol = makeMarker(
        "FilledCircle", size=5, fillColor=SERIES, strokeColor=colors.white
    )
    ys = [y for _, y in points] + [v for v in (baseline, target) if v is not None]
    low, high = min(ys), max(ys)
    pad = (high - low) * 0.1 or abs(high) * 0.1 or 1
    plot.yValueAxis.valueMin, plot.yValueAxis.valueMax = low - pad, high + pad
    xs = sorted(labels)
    plot.xValueAxis.valueMin = min(x for x, _ in points) - 0.5
    plot.xValueAxis.valueMax = max(x for x, _ in points) + 0.5
    plot.xValueAxis.valueSteps = xs
    plot.xValueAxis.labelTextFormat = lambda x: labels.get(x, "")
    for axis in (plot.xValueAxis, plot.yValueAxis):
        axis.labels.fontName, axis.labels.fontSize, axis.labels.fillColor = FONT, 7, MUTED
        axis.strokeColor = RULE
    plot.yValueAxis.labelTextFormat = lambda v: f"{v:,.4g}"
    plot.yValueAxis.visibleGrid = True
    plot.yValueAxis.gridStrokeColor = colors.HexColor("#e2e8f0")
    drawing.add(plot)

    def reference(value, name, colour):
        if value is None:
            return
        y = (
            plot.y
            + (value - plot.yValueAxis.valueMin)
            / (plot.yValueAxis.valueMax - plot.yValueAxis.valueMin)
            * plot.height
        )
        drawing.add(
            Line(
                plot.x,
                y,
                plot.x + plot.width,
                y,
                strokeColor=colour,
                strokeWidth=1.2,
                strokeDashArray=[4, 3],
            )
        )
        drawing.add(
            String(
                plot.x + plot.width + 4,
                y - 3,
                f"{name} {value:,.4g}",
                fontName=FONT,
                fontSize=7,
                fillColor=colour,
            )
        )

    reference(baseline, say("Baseline"), MUTED)
    reference(target, say("Target"), INK)
    return drawing


def _scope_text(user) -> str:
    """Whose data the report holds, for the page footer."""
    if user.has_national_scope:
        parts = [say("all ministries")]
    else:
        parts = [user.ministry.name] if user.scope_ministry_id else []
        if user.is_donor:
            sources = ", ".join(user.funding_sources.values_list("name", flat=True))
            parts.append(say("funded by {sources}", sources=sources or "—"))
    if user.limited_region:
        parts.append(user.limited_region.name)
    return " · ".join(parts) or say("no ministry")


def build(title: str, user, story: list, filename: str, wide=False) -> tuple[bytes, str]:
    """Render ``story`` with the SPIMIS header and footer on every page."""
    from apps.portal.models import SystemSettings

    settings = SystemSettings.load()
    when = timezone.localtime().strftime("%d/%m/%Y %H:%M")
    scope = _scope_text(user)
    who = user.full_name or user.email
    size = landscape(A4) if wide else A4

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setFont(FONT, 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            doc.leftMargin,
            size[1] - 12 * mm,
            f"{settings.portal_short_name} · {settings.institution}",
        )
        canvas.drawRightString(size[0] - doc.rightMargin, size[1] - 12 * mm, title)
        canvas.drawString(
            doc.leftMargin,
            10 * mm,
            say("Generated {when} by {who} · Data for {scope}", when=when, who=who, scope=scope),
        )
        canvas.drawRightString(size[0] - doc.rightMargin, 10 * mm, say("Page {n}", n=doc.page))
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=size,
        title=title,
        author=settings.institution,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
    )
    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buffer.getvalue(), filename
