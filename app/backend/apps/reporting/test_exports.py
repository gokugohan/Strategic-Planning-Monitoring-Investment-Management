"""Report filters, file formats, indicator sheets and programme reports."""

import csv
import io

import pytest
from openpyxl import load_workbook

from apps.budget.models import BudgetAllocation, Expenditure, FundingSource
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.organization.models import Municipality, Sector
from apps.planning.models import Program, StrategicGoal

pytestmark = pytest.mark.django_db


@pytest.fixture
def data(ministries):
    ministries["moh"].sector = Sector.objects.create(code="health", name="Health")
    ministries["moh"].save()
    Municipality.objects.create(code="liquica", name="Liquiçá")
    goal = StrategicGoal.objects.create(
        title="Saúde → todos", ministry=ministries["moh"], framework="sdp"
    )
    programme = Program.objects.create(title="Clinics", ministry=ministries["moh"])
    ind = Indicator.objects.create(
        code="PHC",
        name="Coverage ≥ target",
        unit="%",
        ministry=ministries["moh"],
        goal=goal,
        program=programme,
        frequency="quarterly",
        baseline_value=50,
        target_value=90,
        disaggregations=["municipality"],
    )
    for year, quarter, value in ((2024, None, 55), (2025, 1, 60), (2025, 2, -3), (2026, 1, 80)):
        IndicatorValue.objects.create(
            indicator=ind, period_year=year, period_quarter=quarter, value=value
        )
    IndicatorValue.objects.create(
        indicator=ind,
        period_year=2025,
        period_quarter=1,
        value=40,
        dimension="municipality",
        category="liquica",
    )
    Indicator.objects.create(
        code="MPIE-1", name="=cmd()", unit="count", ministry=ministries["mpie"]
    )
    source = FundingSource.objects.create(code="gov", name="Government")
    for year, amount in ((2025, 100), (2026, 300)):
        line = BudgetAllocation.objects.create(
            title=f"Clinics {year}",
            ministry=ministries["moh"],
            fiscal_year=year,
            amount=amount,
            funding_source=source,
            program=programme,
        )
        Expenditure.objects.create(allocation=line, date=f"{year}-05-01", amount=amount / 2)
    return {"indicator": ind, "programme": programme}


def export(client, user, key, fmt="json", **params):
    client.force_authenticate(user)
    return client.get(f"/api/reports/{key}/export/", {"fmt": fmt, **params})


def test_values_as_of_a_quarter(api_client, admin_user, data):
    resp = export(api_client, admin_user, "indicators-progress", year=2025, quarter=1)
    row = next(r for r in resp.json()["rows"] if r["code"] == "PHC")
    assert (float(row["latest"]), row["latest_period"], row["progress_pct"]) == (
        60,
        "2025 Q1",
        25.0,
    )
    assert "data up to 2025 Q1" in resp.json()["filters"]


def test_filters_narrow_and_unknown_ones_are_refused(api_client, admin_user, data, ministries):
    rows = export(
        api_client, admin_user, "indicators-progress", ministry=ministries["moh"].pk
    ).json()["rows"]
    assert [r["code"] for r in rows] == ["PHC"]
    assert [
        r["code"]
        for r in export(api_client, admin_user, "indicators-progress", framework="sdp").json()[
            "rows"
        ]
    ] == ["PHC"]
    assert export(api_client, admin_user, "indicators-progress", framework="xyz").status_code == 400
    assert export(api_client, admin_user, "indicators-progress", quarter=2).status_code == 400
    assert export(api_client, admin_user, "budget-execution", framework="sdp").status_code == 400
    budget = export(api_client, admin_user, "budget-execution", year=2026).json()["rows"]
    assert [(r["fiscal_year"], r["spent"]) for r in budget] == [(2026, "150.00")]


def test_indicator_values_dataset(api_client, admin_user, data):
    rows = export(api_client, admin_user, "indicator-values", year=2025).json()["rows"]
    phc = [r for r in rows if r["indicator_code"] == "PHC"]
    assert len(phc) == 4
    place = next(r for r in phc if r["dimension"] == "municipality")
    assert (place["category"], place["category_label"]) == ("liquica", "Liquiçá")


def test_strategic_goals_report(api_client, admin_user, planner_user, data):
    rows = export(api_client, admin_user, "strategic-goals").json()["rows"]
    assert rows[0]["title"] == "Saúde → todos" and rows[0]["achievement"] == 75.0
    assert export(api_client, planner_user, "strategic-goals").json()["rows"] == []


def test_csv_keeps_numbers_and_accents_and_blocks_formulas(api_client, admin_user, data):
    resp = export(api_client, admin_user, "indicator-values", "csv")
    text = resp.content.decode("utf-8")
    assert text.startswith("\ufeff")
    rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
    assert "-3.0000" in [r["Value"] for r in rows]
    assert "Liquiçá" in text
    names = export(api_client, admin_user, "indicators-progress", "csv").content.decode()
    assert "'=cmd()" in names


def test_xlsx_numbers_are_numbers(api_client, admin_user, data):
    resp = export(api_client, admin_user, "budget-execution", "xlsx")
    sheet = load_workbook(io.BytesIO(resp.content)).active
    assert sheet["C2"].value == 100 and isinstance(sheet["C2"].value, int | float)
    assert sheet["E2"].value == 50


@pytest.mark.parametrize(
    "key",
    [
        "indicators-progress",
        "indicator-values",
        "strategic-goals",
        "project-proposals",
        "budget-execution",
    ],
)
def test_every_report_renders_as_pdf(api_client, admin_user, data, key):
    resp = export(api_client, admin_user, key, "pdf")
    assert resp.status_code == 200 and resp.content[:5] == b"%PDF-"


def test_indicator_sheets(api_client, admin_user, planner_user, data):
    api_client.force_authenticate(admin_user)
    resp = api_client.get(
        "/api/reports/indicator-sheets/",
        {"year": 2025, "sector": data["indicator"].ministry.sector_id},
    )
    assert resp.status_code == 200 and resp.content[:5] == b"%PDF-"
    assert 'filename="indicator-sheets.pdf"' in resp["Content-Disposition"]
    one = api_client.get("/api/reports/indicator-sheets/", {"indicator": data["indicator"].pk})
    assert "indicator-sheet-PHC.pdf" in one["Content-Disposition"]
    assert api_client.get("/api/reports/indicator-sheets/", {"indicator": "1,x"}).status_code == 400
    # A ministry user gets a sheet only for indicators they may read.
    api_client.force_authenticate(planner_user)
    other = api_client.get("/api/reports/indicator-sheets/", {"indicator": data["indicator"].pk})
    assert other.status_code == 200 and b"PHC" not in other.content


def test_programme_report_and_scope(api_client, admin_user, planner_user, data):
    url = f"/api/reports/programmes/{data['programme'].pk}/"
    api_client.force_authenticate(admin_user)
    resp = api_client.get(url, {"year": 2026})
    assert resp.status_code == 200 and resp.content[:5] == b"%PDF-"
    assert api_client.get("/api/reports/programmes/999999/").status_code == 404
    api_client.force_authenticate(planner_user)
    assert api_client.get(url).status_code == 404


def test_report_list_names_filters(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    reports = {r["key"]: r for r in api_client.get("/api/reports/").data}
    assert reports["budget-execution"]["filters"] == ["ministry", "sector", "year"]
    assert "strategic-goals" in reports
