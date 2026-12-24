"""The published documents behind the official figures of a report, as the last
part of its PDF and as the last sheet of its Excel file."""

from reportlab.lib.units import mm
from reportlab.platypus import Spacer

from apps.budget.models import BudgetAllocation
from apps.official_data.services import documents, loaded

from .pdf import link, para, table
from .words import say

TITLE = "References"
NOTE = (
    "The official figures in this report were taken from these documents. "
    "Other figures were entered by the users of the system."
)
STATUS = {
    "final": "Final",
    "preliminary": "Preliminary",
    "part_year": "Part of the year",
    "projection": "Projection",
    "international": "International estimate",
}
HEADINGS = ["No.", "Document", "Place", "Kind of figures", "Published", "Address"]

# Reports with one record to a row: the kind of record, and the column with its code.
CODES = {
    "indicators-progress": ("indicator", "code"),
    "indicator-values": ("indicator", "indicator_code"),
    "strategic-goals": ("goal", "code"),
    "project-proposals": ("project", "code"),
    "projects": ("project", "code"),
}


def by_code(kind: str, codes) -> list[dict]:
    keys = {f"{kind}:{code}" for code in codes}
    return documents(keys & set(loaded(kind).values()))


def by_id(**ids) -> list[dict]:
    """``by_id(indicator=[…], allocation=[…])``: what these records rest on."""
    keys = set()
    for kind, chosen in ids.items():
        keys |= {key for pk, key in loaded(kind).items() if pk in set(chosen)}
    return documents(keys)


def of_report(key: str, rows: list[dict]) -> list[dict]:
    if key in CODES:
        kind, column = CODES[key]
        return by_code(kind, {row[column] for row in rows})
    # Budget reports: the official allocations of the ministries and years shown.
    shown = {(row["ministry"], row["fiscal_year"], row.get("title")) for row in rows}
    lines = BudgetAllocation.objects.filter(pk__in=loaded("allocation")).values_list(
        "pk", "ministry__name", "fiscal_year", "title"
    )
    lined = key == "budget-lines"
    return by_id(
        allocation=[pk for pk, name, year, title in lines if (name, year, title if lined else None) in shown]
    )


def _published(iso: str) -> str:
    """"2024", "06/2024" or "27/08/2026", as exact as the source gives it."""
    return "/".join(reversed(iso.split("-")))


def _places(places: list) -> str:
    pages = [str(p) for p in places if isinstance(p, int)]
    texts = [p for p in places if not isinstance(p, int)]
    if pages:
        joined = ", ".join(sorted(pages, key=int))
        texts.insert(0, say("page {n}", n=joined) if len(pages) == 1 else say("pages {n}", n=joined))
    return "; ".join(texts)


def _rows(found: list[dict]) -> list[list]:
    return [
        [
            n,
            f"{d['publisher']}, {d['title']}",
            _places(d["places"]),
            say(STATUS[d["status"]]),
            _published(d["published"]),
            d["url"],
        ]
        for n, d in enumerate(found, 1)
    ]


def in_pdf(found: list[dict], width: float) -> list:
    """The part of a PDF, ``width`` wide; nothing without official figures."""
    if not found:
        return []
    narrow = [11 * mm, 27 * mm, 23 * mm]  # number, kind and date
    number, kind, published = narrow
    document, place, address = (share * (width - sum(narrow)) for share in (0.37, 0.31, 0.32))
    return [
        Spacer(1, 8),
        para(say(TITLE), "h2"),
        para(say(NOTE), "muted"),
        Spacer(1, 4),
        table(HEADINGS, [[*row[:-1], link(row[-1])] for row in _rows(found)], widths=[number, document, place, kind, published, address]),
    ]


def in_workbook(workbook, found: list[dict]) -> None:
    """A last sheet; the figures stay on the first."""
    if not found:
        return
    sheet = workbook.create_sheet(say(TITLE))
    sheet.append([say(NOTE)])
    sheet.append([say(h) for h in HEADINGS])
    for row in _rows(found):
        sheet.append(row)
        address = sheet.cell(sheet.max_row, len(row))
        address.hyperlink = address.value
    for column, width in zip("ABCDEF", (6, 60, 50, 22, 12, 60), strict=True):
        sheet.column_dimensions[column].width = width
