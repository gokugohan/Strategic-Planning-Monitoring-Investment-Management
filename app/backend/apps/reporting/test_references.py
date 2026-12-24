"""Excel and PDF reports name the documents behind their official figures."""

import io
from unittest.mock import patch

import pytest
from django.core.management import call_command
from openpyxl import load_workbook

from apps.budget.models import BudgetAllocation, FundingSource
from apps.indicators.models import Indicator
from apps.official_data import services
from apps.organization.models import Ministry
from apps.planning.models import Program
from apps.reporting import references
from apps.reporting.exporters import _pdf_cell

REPORT = "/api/reports/{}/export/?fmt={}"


@pytest.fixture
def client(api_client, admin_user):
    call_command("seed_org")
    call_command("seed_workflows")
    api_client.force_authenticate(admin_user)
    return api_client


@pytest.fixture
def official(client, admin_user):
    services.load(admin_user)
    return client


def workbook(client, url):
    resp = client.get(url)
    assert resp.status_code == 200
    return load_workbook(io.BytesIO(resp.content))


def cited(client, url, sheet="References"):
    """Document -> place, from the last sheet."""
    book = workbook(client, url)
    assert book.sheetnames[-1] == sheet and book.sheetnames[0] != sheet
    return {row[1]: row[2] for row in book[sheet].iter_rows(min_row=3, values_only=True)}


def in_pdf(client, url):
    """The documents given to each references part of the PDF."""
    parts = []
    real = references.in_pdf

    def spy(found, width):
        parts.append([d["id"] for d in found])
        return real(found, width)

    with patch.object(references, "in_pdf", spy):
        resp = client.get(url)
    assert resp.status_code == 200 and resp.content.startswith(b"%PDF")
    return parts


@pytest.mark.django_db
def test_no_references_without_official_figures(client):
    Indicator.objects.create(code="own", name="Own", unit="%", ministry=Ministry.objects.first())
    assert len(workbook(client, REPORT.format("indicators-progress", "xlsx")).sheetnames) == 1
    assert in_pdf(client, REPORT.format("indicators-progress", "pdf")) == [[]]


@pytest.mark.django_db
def test_budget_report_names_only_the_years_and_ministries_in_it(official):
    health = Ministry.objects.get(code="moh")
    url = REPORT.format("budget-execution", "xlsx")
    for key in ("budget-execution", "budget-lines"):
        url = REPORT.format(key, "xlsx")
        [(title, place)] = cited(official, f"{url}&year=2023&ministry={health.pk}").items()
        assert "Conta Geral do Estado 2023" in title and place == "page 657"
        assert len(cited(official, url)) == 4
    # A line of somebody else, though of the same ministry and year.
    BudgetAllocation.objects.filter(ministry=health, fiscal_year=2023).delete()
    BudgetAllocation.objects.create(
        title="Own", ministry=health, fiscal_year=2023, amount=1, funding_source=FundingSource.objects.first()
    )
    assert workbook(official, f"{url}&year=2023&ministry={health.pk}").sheetnames[-1] != "References"


@pytest.mark.django_db
def test_every_report_names_its_documents(official, admin_user):
    for key, expected in {
        "indicators-progress": "World Development Indicators",
        "indicator-values": "Thematic Report: Disability",
        "strategic-goals": "Strategic Development Plan",
        "project-proposals": "Projetos Plurianuais",
        "projects": "Projetos Plurianuais",
    }.items():
        assert any(expected in title for title in cited(official, REPORT.format(key, "xlsx"))), key
        assert in_pdf(official, REPORT.format(key, "pdf")) != [[]], key
    # Other formats hold the rows only.
    for fmt in ("csv", "json"):
        assert b"worldbank.org" not in official.get(REPORT.format("indicators-progress", fmt)).content

    admin_user.language = "pt"
    admin_user.save()
    places = cited(official, REPORT.format("budget-execution", "xlsx"), sheet="Referências")
    assert all(p.startswith("página") for p in places.values())


@pytest.mark.django_db
def test_comparison_sheets_programme_and_donor_report(official):
    both = cited(official, "/api/compare-years/export/?fmt=xlsx&a=2023&b=2024")
    assert any("Estado 2023" in t for t in both) and not any("quarter 2025" in t for t in both)

    growth = Indicator.objects.get(code="TL-GDP-NONOIL")
    url = f"/api/reports/indicator-sheets/?indicator={growth.pk}"
    assert in_pdf(official, url) == [["or-2026", "inetl-gdp-2025"]]

    health = Ministry.objects.get(code="moh")
    line = BudgetAllocation.objects.get(ministry=health, fiscal_year=2024)
    line.program = Program.objects.create(title="Health", ministry=health)
    line.save()
    assert in_pdf(official, f"/api/reports/programmes/{line.program_id}/?year=2024") == [["cge-2024"]]

    donor = f"donor-report/export/?fmt=xlsx&year=2024&funding_source={line.funding_source_id}"
    assert any("Estado 2024" in title for title in cited(official, f"/api/reports/{donor}"))


def test_numbers_in_print_end_without_a_point():
    assert [_pdf_cell(v) for v in (17273.0017, 45.0, 2.5, 100.25)] == ["17,273", "45", "2.5", "100.25"]
