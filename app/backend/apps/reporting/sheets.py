"""Indicator sheets (one page per indicator) and programme reports, as PDF."""

from collections import defaultdict
from decimal import Decimal

from django.db.models import Q, Sum
from django.http import Http404
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Spacer

from apps.budget.models import BudgetAllocation
from apps.indicators.disaggregation import category_choices
from apps.indicators.models import Frequency, Indicator, IndicatorStatus
from apps.indicators.progress import counted, period_label, standing
from apps.planning.models import Program
from apps.rbac.permissions import scope_queryset_to_user
from apps.rbac.scoping import readable_values

from . import references
from .filters import as_of, describe, sentence, until
from .pdf import build, fit_widths, para, table, trend_chart
from .words import say

MAX_SHEETS = 500
WIDTH = 180 * mm


def num(value) -> str:
    if value is None:
        return "—"
    return f"{Decimal(value).normalize():,f}"


def with_year(value, year):
    return "—" if value is None else f"{num(value)}" + (f" ({year})" if year else "")


def money(value) -> str:
    return f"USD {value:,.0f}"


def pct(value) -> str:
    return "—" if value is None else f"{value}%"


def indicators_for(user, filters):
    qs = scope_queryset_to_user(
        Indicator.objects.filter(status=IndicatorStatus.ACTIVE)
        .select_related("ministry__sector", "goal", "program")
        .prefetch_related("targets", readable_values(user))
        .order_by("code"),
        user,
    )
    for key, field in (
        ("indicator", "pk__in"),
        ("ministry", "ministry_id"),
        ("sector", "ministry__sector_id"),
        ("program", "program_id"),
        ("framework", "goal__framework"),
    ):
        if key in filters:
            qs = qs.filter(**{field: filters[key]})
    return qs


def _position(v):
    return v.period_year + ((v.period_quarter - 0.5) / 4 if v.period_quarter else 0.5)


def indicator_sheet(ind, filters, official) -> list:
    """``official``: the keys of the loaded official indicators, by id."""
    values = as_of(counted(ind.values.all()), filters)
    if ind.frequency == Frequency.ANNUAL:  # quarterly rows here are entry errors
        values = [v for v in values if v.period_quarter is None]
    totals = sorted((v for v in values if v.dimension == ""), key=_position)
    latest, target, reached = standing(ind, values, filters)
    story = [
        para(f"{ind.code} — {ind.name}", "title"),
        para(ind.description or "", "muted"),
        Spacer(1, 4),
    ]
    goal = ind.goal if ind.goal and not ind.goal.is_deleted else None
    programme = ind.program if ind.program and not ind.program.is_deleted else None
    facts = [
        ("Responsible ministry", ind.ministry.name),
        ("Sector", ind.ministry.sector.name if ind.ministry.sector else "—"),
        (
            "Goal",
            f"{say(goal.get_framework_display())}: {goal.code} {goal.title}".strip() if goal else "—",
        ),
        ("Programme", programme.title if programme else "—"),
        ("Unit · frequency", f"{ind.unit} · {say(ind.get_frequency_display())}"),
        ("Direction", say(ind.get_direction_display())),
        ("Formula", ind.formula or "—"),
        ("Definition version", ind.version),
    ]
    story.append(table(["", ""], [(say(k), v) for k, v in facts], widths=[45 * mm, 135 * mm]))
    story += [
        Spacer(1, 6),
        table(
            ["Baseline", "Current", "Target", "Achievement"],
            [
                [
                    with_year(ind.baseline_value, ind.baseline_year),
                    f"{num(latest.value)} ({period_label(latest)})" if latest else say("No data"),
                    with_year(*target),
                    pct(reached),
                ]
            ],
            widths=[45 * mm] * 4,
        ),
    ]
    targets = list(ind.targets.all())
    if targets:
        rows = [(t.year, num(t.value), t.source) for t in targets]
        if ind.target_value is not None:
            rows.append((ind.target_year or "—", num(ind.target_value), say("Final target")))
        story += [
            para(say("Yearly targets"), "h3"),
            table(
                ["Year", f"{say('Target')} ({ind.unit})", "Source"],
                rows,
                widths=[25 * mm, 45 * mm, 110 * mm],
                right={1},
            ),
        ]
    if totals:
        points = [(_position(v), float(v.value)) for v in totals]
        years = range(totals[0].period_year, totals[-1].period_year + 1)
        story += [
            para(say("Trend"), "h3"),
            trend_chart(
                points,
                {y + 0.5: str(y) for y in years},
                baseline=None if ind.baseline_value is None else float(ind.baseline_value),
                target=None if ind.target_value is None else float(ind.target_value),
            ),
            para(say("Values over time"), "h3"),
            table(
                ["Period", f"{say('Value')} ({ind.unit})", "Entered", "Source"],
                [
                    [
                        period_label(v),
                        num(v.value),
                        v.created_at.date().isoformat(),
                        say(v.get_source_display()),
                    ]
                    for v in reversed(totals)
                ],
                widths=[35 * mm, 40 * mm, 35 * mm, 40 * mm],
                right={1},
            ),
        ]
    else:
        story.append(para(say("No values recorded for this period."), "muted"))

    breakdown = []
    by_dimension = defaultdict(list)
    for v in values:
        if v.dimension:
            by_dimension[v.dimension].append(v)
    for dimension, rows in sorted(by_dimension.items()):
        newest = max((v.period_year, v.period_quarter or 0) for v in rows)
        labels = dict(category_choices(dimension) or [])
        breakdown += [
            [
                sentence(say(dimension)),
                say(labels.get(v.category, v.category)),
                period_label(v),
                num(v.value),
            ]
            for v in sorted(rows, key=lambda v: v.category)
            if (v.period_year, v.period_quarter or 0) == newest
        ]
    if breakdown:
        story += [
            para(say("Latest breakdowns"), "h3"),
            table(
                ["Dimension", "Group", "Period", f"{say('Value')} ({ind.unit})"],
                breakdown,
                widths=[35 * mm, 60 * mm, 35 * mm, 40 * mm],
                right={3},
            ),
        ]
    if ind.pk in official:
        story += references.in_pdf(references.documents({official[ind.pk]}), WIDTH)
    return story


def indicator_sheets_pdf(user, filters, names) -> tuple[bytes, str]:
    indicators = list(indicators_for(user, filters)[: MAX_SHEETS + 1])
    if len(indicators) > MAX_SHEETS:
        from rest_framework.exceptions import ValidationError

        raise ValidationError({"detail": f"More than {MAX_SHEETS} indicators; narrow the filters."})
    title = say("Indicator sheets")
    story = [
        para(title, "title"),
        para(sentence(describe(filters, names)), "muted"),
        Spacer(1, 8),
    ]
    if not indicators:
        story.append(para(say("No indicators match these filters.")))
    else:
        story.append(
            table(
                *_contents(indicators, filters),
                right={3},
            )
        )
    official = references.loaded("indicator")
    for ind in indicators:
        story += [PageBreak(), *indicator_sheet(ind, filters, official)]
    single = len(indicators) == 1 and "indicator" in filters
    filename = f"indicator-sheet-{indicators[0].code}.pdf" if single else "indicator-sheets.pdf"
    return build(title, user, story, filename)


def programme_pdf(user, programme_id, filters) -> tuple[bytes, str]:
    programme = (
        scope_queryset_to_user(
            Program.objects.select_related("ministry__sector", "objective__outcome__goal"), user
        )
        .filter(pk=programme_id)
        .first()
    )
    if programme is None:
        raise Http404
    year = filters.get("year") or _latest_budget_year(user, programme)
    years = list(range(year - 4, year + 1))
    lines = list(
        scope_queryset_to_user(
            BudgetAllocation.objects.filter(program=programme, fiscal_year__in=years)
            .select_related("ministry", "funding_source")
            .annotate(
                spent_total=Sum("expenditures__amount", filter=Q(expenditures__is_deleted=False))
            )
            .order_by("fiscal_year", "title"),
            user,
        )
    )
    sheet_filters = {
        "year": year,
        **({"quarter": filters["quarter"]} if "quarter" in filters else {}),
    }
    indicators = list(indicators_for(user, {"program": programme.pk}))

    story = [para(programme.title, "title")]
    objective = programme.objective
    chain = []
    if objective and not objective.is_deleted:
        outcome = objective.outcome
        chain = [
            ("Goal", outcome.goal.title),
            ("Outcome", outcome.title),
            ("Objective", objective.title),
        ]
    facts = [
        ("Responsible ministry", programme.ministry.name),
        ("Sector", programme.ministry.sector.name if programme.ministry.sector else "—"),
        *chain,
        ("Status", say(programme.get_status_display())),
        ("Target year", programme.target_year or "—"),
        (
            "Budget ceiling",
            money(programme.budget_ceiling)
            if programme.budget_ceiling and not user.reads_as_donor(programme.ministry_id)
            else "—",
        ),
    ]
    story += [
        para(programme.description, "muted"),
        Spacer(1, 4),
        table(["", ""], [(say(k), v) for k, v in facts], widths=[45 * mm, 135 * mm]),
    ]

    def year_row(y):
        budget = sum((a.amount for a in lines if a.fiscal_year == y), Decimal(0))
        spent = sum((a.spent_total or 0 for a in lines if a.fiscal_year == y), Decimal(0))
        return [
            y,
            money(budget) if budget else "—",
            money(spent) if budget else "—",
            pct(round(float(spent / budget * 100), 1)) if budget else "—",
        ]

    story += [
        para(say("Budget and execution"), "h2"),
        table(
            ["Fiscal year", "Budget", "Spent", "Execution"],
            [year_row(y) for y in years],
            widths=[30 * mm, 50 * mm, 50 * mm, 30 * mm],
            right={1, 2, 3},
        ),
    ]
    current = [a for a in lines if a.fiscal_year == year]
    if current:
        story += [
            para(say("Budget lines {year}", year=year), "h3"),
            table(
                ["Budget line", "Ministry", "Funding source", "Budget", "Spent"],
                [
                    [
                        a.title,
                        a.ministry.name,
                        a.funding_source.name,
                        money(a.amount),
                        money(a.spent_total or 0),
                    ]
                    for a in current
                ],
                widths=[55 * mm, 40 * mm, 35 * mm, 25 * mm, 25 * mm],
                right={3, 4},
            ),
        ]
    story.append(
        para(
            say("Indicators (data up to {period})", period=until(sheet_filters)),
            "h2",
        )
    )
    if not indicators:
        story.append(para(say("No indicators are linked to this programme."), "muted"))
    else:
        rows = []
        for i in indicators:
            latest, target, reached = standing(i, i.values.all(), sheet_filters)
            rows.append(
                [
                    i.code,
                    i.name,
                    with_year(i.baseline_value, i.baseline_year),
                    f"{num(latest.value)} ({period_label(latest)})" if latest else say("No data"),
                    with_year(*target),
                    pct(reached),
                ]
            )
        story.append(
            KeepTogether(
                table(
                    ["Code", "Indicator", "Baseline", "Current", "Target", "Achievement"],
                    rows,
                    widths=[28 * mm, 52 * mm, 25 * mm, 28 * mm, 25 * mm, 22 * mm],
                    right={5},
                )
            )
        )
    # The documents of an indicator are on its own sheet, those of the budget here.
    story += references.in_pdf(references.by_id(allocation=[a.pk for a in lines]), WIDTH)
    official = references.loaded("indicator")
    for ind in indicators:
        story += [PageBreak(), *indicator_sheet(ind, sheet_filters, official)]
    return build(
        f"{say('Programme report')} — {programme.title}", user, story, f"programme-{programme.pk}.pdf"
    )


def _latest_budget_year(user, programme) -> int:
    from django.utils import timezone

    current = timezone.localdate().year
    latest = (
        scope_queryset_to_user(
            BudgetAllocation.objects.filter(program=programme, fiscal_year__lte=current), user
        )
        .order_by("-fiscal_year")
        .values_list("fiscal_year", flat=True)
        .first()
    )
    return latest or current


def _contents(indicators, filters):
    """Header, rows and widths of the contents table of the sheets."""
    header = ["Code", "Indicator", "Ministry", "Achievement"]
    rows = [
        [
            i.code,
            i.name,
            i.ministry.name,
            pct(standing(i, i.values.all(), filters).achievement),
        ]
        for i in indicators
    ]
    return header, rows, fit_widths(header, rows, A4[0] - 30 * mm)
