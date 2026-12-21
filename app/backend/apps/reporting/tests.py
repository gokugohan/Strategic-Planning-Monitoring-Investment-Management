import io

import pytest

from apps.budget.models import BudgetAllocation, Expenditure, FundingSource


@pytest.fixture
def budget_data(db, ministries):
    gov = FundingSource.objects.create(
        code="gov", name="Government", source_type=FundingSource.SourceType.GOVERNMENT
    )
    a1 = BudgetAllocation.objects.create(
        title="MPIE roads",
        ministry=ministries["mpie"],
        fiscal_year=2026,
        amount="1000000.00",
        funding_source=gov,
    )
    Expenditure.objects.create(allocation=a1, date="2026-01-01", amount="250000.00")
    BudgetAllocation.objects.create(
        title="MoH clinics",
        ministry=ministries["moh"],
        fiscal_year=2026,
        amount="500000.00",
        funding_source=gov,
    )
    return a1


@pytest.mark.django_db
def test_report_list_requires_auth(api_client):
    assert api_client.get("/api/reports/").status_code == 401


@pytest.mark.django_db
def test_report_list(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/reports/")
    assert resp.status_code == 200
    keys = {r["key"] for r in resp.data}
    assert {"indicators-progress", "project-proposals", "budget-execution"} <= keys


@pytest.mark.django_db
def test_csv_export(api_client, admin_user, budget_data):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/reports/budget-execution/export/?fmt=csv")
    assert resp.status_code == 200
    assert resp["Content-Type"].startswith("text/csv")
    body = resp.content.decode()
    assert "Ministry" in body and "Execution %" in body
    assert "MPIE" in body  # ministry rows present
    assert body.count("\n") >= 2  # header + 2 ministry rows


@pytest.mark.django_db
def test_json_export_scoped(api_client, planner_user, budget_data):
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/reports/budget-execution/export/?fmt=json")
    assert resp.status_code == 200
    rows = resp.json()["rows"]
    # planner is MPIE-scoped -> only MPIE row
    assert len(rows) == 1
    assert rows[0]["ministry"] == "MPIE"


@pytest.mark.django_db
def test_xlsx_export(api_client, admin_user, budget_data):
    from openpyxl import load_workbook

    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/reports/budget-execution/export/?fmt=xlsx")
    assert resp.status_code == 200
    assert "spreadsheetml" in resp["Content-Type"]
    wb = load_workbook(io.BytesIO(resp.content))
    assert wb.active.max_row >= 3  # header + 2 rows


@pytest.mark.django_db
def test_pdf_export(api_client, admin_user, budget_data):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/reports/budget-execution/export/?fmt=pdf")
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/pdf"
    assert resp.content[:5] == b"%PDF-"


@pytest.mark.django_db
def test_unknown_report_404(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    assert api_client.get("/api/reports/nope/export/?fmt=csv").status_code == 404


@pytest.mark.django_db
def test_bad_format_400(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/reports/budget-execution/export/?fmt=docx")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_email_progress_report_task(admin_user, ministries, mailoutbox):
    from apps.indicators.models import Direction, Indicator
    from apps.reporting.tasks import email_progress_report

    Indicator.objects.create(
        code="I-1",
        name="Coverage",
        unit="%",
        ministry=ministries["mpie"],
        direction=Direction.INCREASE,
        baseline_value="10",
        target_value="20",
    )
    sent = email_progress_report()
    assert sent >= 1
    assert len(mailoutbox) == 1
    assert mailoutbox[0].attachments  # CSV attached
    assert mailoutbox[0].attachments[0][0] == "indicators-progress.csv"
