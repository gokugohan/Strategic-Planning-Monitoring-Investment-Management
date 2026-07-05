from datetime import date

import pytest

from apps.budget.models import BudgetAllocation, Expenditure, FundingSource


@pytest.fixture
def gov_source(db):
    return FundingSource.objects.create(
        code="gov", name="Government", source_type=FundingSource.SourceType.GOVERNMENT
    )


@pytest.mark.django_db
def test_create_allocation_sets_created_by(api_client, planner_user, ministries, gov_source):
    api_client.force_authenticate(planner_user)
    resp = api_client.post(
        "/api/budget-allocations/",
        {
            "title": "Roads",
            "ministry": ministries["mpie"].id,
            "fiscal_year": 2026,
            "amount": "1000000.00",
            "funding_source": gov_source.id,
        },
        format="json",
    )
    assert resp.status_code == 201, resp.data
    alloc = BudgetAllocation.objects.get(id=resp.data["id"])
    assert alloc.created_by == planner_user
    assert resp.data["spent"] == "0"
    assert resp.data["execution_rate"] == 0.0


@pytest.mark.django_db
def test_execution_rate_reflects_expenditures(api_client, planner_user, ministries, gov_source):
    alloc = BudgetAllocation.objects.create(
        title="Roads",
        ministry=ministries["mpie"],
        fiscal_year=2026,
        amount="1000000.00",
        funding_source=gov_source,
    )
    Expenditure.objects.create(allocation=alloc, date=date(2026, 1, 1), amount="250000.00")
    api_client.force_authenticate(planner_user)
    resp = api_client.get(f"/api/budget-allocations/{alloc.id}/")
    assert resp.status_code == 200
    assert resp.data["spent"] == "250000.00"
    assert resp.data["remaining"] == "750000.00"
    assert resp.data["execution_rate"] == 25.0


@pytest.mark.django_db
def test_allocation_scoped_to_ministry(api_client, planner_user, ministries, gov_source):
    BudgetAllocation.objects.create(
        title="MPIE",
        ministry=ministries["mpie"],
        fiscal_year=2026,
        amount="100",
        funding_source=gov_source,
    )
    BudgetAllocation.objects.create(
        title="MoH",
        ministry=ministries["moh"],
        fiscal_year=2026,
        amount="100",
        funding_source=gov_source,
    )
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/budget-allocations/")
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["title"] == "MPIE"


@pytest.mark.django_db
def test_summary_aggregates_by_ministry_year(api_client, planner_user, ministries, gov_source):
    alloc = BudgetAllocation.objects.create(
        title="A",
        ministry=ministries["mpie"],
        fiscal_year=2026,
        amount="1000.00",
        funding_source=gov_source,
    )
    Expenditure.objects.create(allocation=alloc, date=date(2026, 1, 1), amount="400.00")
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/budget-allocations/summary/")
    assert resp.status_code == 200
    assert len(resp.data) == 1
    row = resp.data[0]
    assert row["allocated"] == "1000.00"
    assert row["spent"] == "400.00"
    assert row["execution_rate"] == 40.0
