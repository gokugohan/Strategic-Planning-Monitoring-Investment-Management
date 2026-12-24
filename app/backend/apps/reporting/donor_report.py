"""Donor report (Spec §8.13): what one funding source paid for in a fiscal year.

A general layout in sections that the person chooses. The project documents
name UNDP and the World Bank but describe no form of theirs, so this follows
neither. Everything is limited to what the person may read.
"""

import io
from decimal import Decimal

from django.db.models import Q
from django.shortcuts import get_object_or_404
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import Spacer
from rest_framework.exceptions import ValidationError

from apps.budget.models import BudgetAllocation, FundingSource
from apps.budget.totals import with_totals
from apps.indicators.models import Indicator
from apps.proposals.models import ProjectProposal
from apps.rbac.scoping import scope_queryset_to_user

from . import references
from .exporters import FORMATS, _pdf_cell, _xlsx_cell
from .pdf import build, fit_widths, para, table
from .reports import REPORTS, indicator_progress_rows, project_rows
from .words import say

KEY = "donor-report"
SECTIONS = [
    ("money", "Budget and execution"),
    ("projects", "Projects"),
    ("results", "Results of funded programmes"),
    ("lines", "Budget lines"),
]
DONOR_FORMATS = [f for f in FORMATS if f in ("xlsx", "pdf")]
MONEY = ["Allocated", "Committed", "Spent", "Available", "Execution %"]
PROJECT_COLUMNS = ("code", "title", "ministry", "municipality", "stage", "physical_progress")


def visible_sources(user):
    """Sources a person may report on: a partner, only its own."""
    if user.is_donor and not user.has_national_scope and user.scope_ministry_id is None:
        return FundingSource.objects.filter(donor_accounts=user)
    return FundingSource.objects.all()


def _money(lines) -> list:
    allocated = sum((a.amount for a in lines), Decimal(0))
    committed = sum((a.committed_total for a in lines), Decimal(0))
    spent = sum((a.spent_total for a in lines), Decimal(0))
    rate = round(float(spent / allocated * 100), 1) if allocated else None
    return [allocated, committed, spent, allocated - committed - spent, rate]


def _grouped(lines, key) -> dict:
    groups = {}
    for a in lines:
        groups.setdefault(key(a), []).append(a)
    return groups


def sections_of(user, filters, chosen) -> tuple[FundingSource, list, list]:
    """(source, [(title, headings, rows)], documents) of the chosen sections, or
    of all; ``documents`` are those behind the official figures in them."""
    chosen = chosen or [k for k, _ in SECTIONS]
    missing = {k: ["Choose one."] for k in ("funding_source", "year") if k not in filters}
    if missing:
        raise ValidationError(missing)
    source = get_object_or_404(visible_sources(user), pk=filters["funding_source"])
    year = filters["year"]
    lines = list(
        with_totals(
            scope_queryset_to_user(
                BudgetAllocation.objects.filter(funding_source=source, fiscal_year=year), user
            ).select_related("ministry", "program", "proposal")
        ).order_by("ministry__name", "title")
    )
    project_ids = {a.proposal_id for a in lines if a.proposal_id}
    out = []
    shown = {}  # records in the chosen sections, by kind
    if set(chosen) & {"money", "projects", "lines"}:
        shown["allocation"] = [a.pk for a in lines]
    if "money" in chosen:
        by_ministry = _grouped(lines, lambda a: a.ministry.name)
        rows = [[name, *_money(own)] for name, own in by_ministry.items()]
        if len(rows) > 1:
            rows.append([say("Total"), *_money(lines)])
        out.append(("Budget and execution", ["Ministry", *MONEY], rows))
    if "projects" in chosen:
        shown["project"] = project_ids
        labels = dict(REPORTS["projects"].columns)
        money = {pk: _money(own) for pk, own in _grouped(lines, lambda a: a.proposal_id).items()}
        rows = [
            [r[k] for k in PROJECT_COLUMNS] + [money[r["id"]][0], money[r["id"]][2]]
            for r in project_rows(user, {}, Q(pk__in=project_ids))
        ]
        headings = [labels[k] for k in PROJECT_COLUMNS]
        out.append(("Projects", [*headings, "Allocated by this source", "Spent"], rows))
    if "results" in chosen:
        programmes = {a.program_id for a in lines if a.program_id} | set(
            ProjectProposal.objects.filter(pk__in=project_ids, program__isnull=False).values_list(
                "program", flat=True
            )
        )
        report = REPORTS["indicators-progress"]
        rows = indicator_progress_rows(user, {"year": year}, Q(program__in=programmes))
        shown["indicator"] = Indicator.objects.filter(code__in=[r["code"] for r in rows]).values_list("pk", flat=True)
        out.append((
            "Results of funded programmes", report.column_labels,
            [[r[k] for k in report.column_keys] for r in rows],
        ))
    if "lines" in chosen:
        rows = [
            [
                a.title, a.ministry.name, a.program.title if a.program else None,
                a.proposal.code if a.proposal else None, *_money([a]),
            ]
            for a in lines
        ]
        out.append(("Budget lines", ["Budget line", "Ministry", "Programme", "Project", *MONEY], rows))
    return source, out, references.by_id(**shown)


def donor_report(user, filters, chosen, fmt, title="") -> tuple[bytes, str]:
    source, sections, documents = sections_of(user, filters, chosen)
    heading = title or say("Donor report")
    subtitle = f"{source.name} · {say('Fiscal year')} {filters['year']}"
    if fmt == "xlsx":
        from openpyxl import Workbook

        wb = Workbook()
        wb.remove(wb.active)
        for name, headings, rows in sections:
            ws = wb.create_sheet(say(name)[:31])
            ws.append([_xlsx_cell(f"{heading} · {subtitle}")])
            ws.append([say(h) for h in headings])
            for row in rows:
                ws.append([_xlsx_cell(v) for v in row])
        references.in_workbook(wb, documents)
        buffer = io.BytesIO()
        wb.save(buffer)
        return buffer.getvalue(), f"{KEY}.xlsx"

    story = [para(heading, "title"), para(subtitle, "muted"), Spacer(1, 6)]
    for name, headings, rows in sections:
        cells = [[_pdf_cell(v) for v in row] for row in rows]
        numeric = {
            i for i in range(len(headings))
            if any(isinstance(r[i], int | float | Decimal) for r in rows)
        }
        story += [
            para(say(name), "h2"),
            table(
                headings, cells,
                fit_widths([say(h) for h in headings], cells, landscape(A4)[0] - 36 * mm),
                right=numeric,
            )
            if rows
            else para(say("No data matches these filters."), "muted"),
        ]
    story += references.in_pdf(documents, landscape(A4)[0] - 36 * mm)
    return build(heading, user, story, f"{KEY}.pdf", wide=True)
