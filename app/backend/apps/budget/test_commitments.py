"""Commitments beside allocations and spending: SRS BUD-003, "financial stages
aggregate correctly without double counting"."""

from datetime import date, timedelta

import pytest

from apps.budget.models import BudgetAllocation, Commitment, Expenditure, FundingSource
from apps.common.models import AuditLog
from apps.rbac.test_scoping import person

pytestmark = pytest.mark.django_db
LINES, COMMITMENTS, SPENDING = (
    "/api/budget-allocations/", "/api/commitments/", "/api/expenditures/",
)


@pytest.fixture
def line(ministries):
    source = FundingSource.objects.create(code="gov", name="Government")
    return BudgetAllocation.objects.create(
        title="Roads", ministry=ministries["mpie"], fiscal_year=2026, amount=100,
        funding_source=source,
    )


@pytest.fixture
def client(api_client, finance_user):
    api_client.force_authenticate(finance_user)
    return api_client


@pytest.fixture
def commit(client, line):
    def send(amount, **fields):
        body = {"allocation": line.pk, "amount": amount, "date": "2026-02-01",
                "description": "Bridge works", **fields}
        return client.post(COMMITMENTS, body, format="json")

    return send


@pytest.fixture
def spend(client, line):
    def send(amount, **fields):
        body = {"allocation": line.pk, "amount": amount, "date": "2026-02-01", **fields}
        return client.post(SPENDING, body, format="json")

    return send


def money(client, line):
    row = client.get(f"{LINES}{line.pk}/").data
    return tuple(float(row[k]) for k in ("spent", "committed", "remaining"))


def test_a_payment_uses_up_its_commitment(client, line, commit, spend):
    contract = commit("60", stage="obligation", reference="C-1").data
    assert money(client, line) == (0, 60, 40)
    assert spend("20", commitment=contract["id"]).status_code == 201
    assert money(client, line) == (20, 40, 40)
    assert spend("40").status_code == 201
    assert money(client, line) == (60, 40, 0)
    shown = client.get(f"{COMMITMENTS}{contract['id']}/").data
    assert (shown["paid"], shown["open"]) == ("20.00", "40.00")

    # The same figures everywhere, each amount counted once.
    summary = client.get(f"{LINES}summary/").data[0]
    dashboard = client.get("/api/dashboard/summary/").data["budget"]
    report = client.get("/api/reports/budget-execution/export/?fmt=json").json()
    report = (report["rows"] if isinstance(report, dict) else report)[0]
    for figures in (summary, dashboard, report):
        assert [float(figures[k]) for k in ("allocated", "committed", "spent")] == [100, 40, 60]
    assert float(report["available"]) == 0


def test_nothing_goes_beyond_the_allocation(client, line, commit, spend):
    first = commit("60").data
    assert "allocation" in str(commit("41").data["amount"])
    assert "allocation" in str(spend("41").data["amount"])
    assert "commitment" in str(spend("61", commitment=first["id"]).data["amount"])
    payment = spend("50", commitment=first["id"]).data
    url = f"{COMMITMENTS}{first['id']}/"
    assert client.patch(url, {"amount": "49"}, format="json").status_code == 400
    assert client.patch(url, {"amount": "101"}, format="json").status_code == 400
    # What the contract did not need is free again.
    assert client.patch(url, {"amount": "50"}, format="json").status_code == 200
    assert money(client, line) == (50, 0, 50)
    lower = client.patch(f"{LINES}{line.pk}/", {"amount": "40"}, format="json")
    assert "spent" in str(lower.data["amount"])
    assert commit("50").status_code == 201
    lower = client.patch(f"{LINES}{line.pk}/", {"amount": "90"}, format="json")
    assert "committed" in str(lower.data["amount"])
    # Taking the payment off its commitment would need money that is not there.
    refused = client.patch(f"{SPENDING}{payment['id']}/", {"commitment": None}, format="json")
    assert refused.status_code == 400


@pytest.mark.parametrize("fields", [
    {"amount": "0"}, {"amount": "-1"}, {"description": ""}, {"stage": "paid"},
    {"date": "2025-12-31"}, {"date": str(date.today() + timedelta(days=1))},
])
def test_impossible_commitments(commit, fields):
    response = commit(**{"amount": "10", **fields})
    assert response.status_code == 400 and list(response.data) == list(fields)


def test_commitment_of_another_line(client, line, commit, spend, ministries):
    other = BudgetAllocation.objects.create(
        title="Ports", ministry=ministries["mpie"], fiscal_year=2026, amount=100,
        funding_source=line.funding_source,
    )
    foreign = commit("10", allocation=other.pk).data["id"]
    assert "commitment" in spend("5", commitment=foreign).data
    assert client.patch(
        f"{COMMITMENTS}{foreign}/", {"allocation": line.pk}, format="json"
    ).status_code == 400


def test_deleting_and_restoring_obey_the_limits(
    client, commit, spend, admin_user, django_capture_on_commit_callbacks
):
    paid = commit("60").data["id"]
    payment = spend("10", commitment=paid).data["id"]
    assert "Payments" in str(client.delete(f"{COMMITMENTS}{paid}/").data["detail"])
    assert client.delete(f"{SPENDING}{payment}/").status_code == 204
    assert client.delete(f"{COMMITMENTS}{paid}/").status_code == 204
    assert commit("70").status_code == 201

    client.force_authenticate(admin_user)

    def restore(model, pk):
        body = {"entity_model": f"budget.{model}", "id": pk}
        return client.post("/api/recycle-bin/restore/", body, format="json")

    assert "commitment first" in str(restore("Expenditure", payment).data["detail"])
    assert "remains" in str(restore("Commitment", paid).data["detail"])
    Commitment.objects.get(amount=70).delete()
    assert restore("Commitment", paid).status_code == 200
    assert restore("Expenditure", payment).status_code == 200
    assert AuditLog.objects.filter(entity="budget.Commitment", action="restore").exists()


def test_who_may_commit(api_client, line, ministries):
    kept = Commitment.objects.create(
        allocation=line, amount=10, date="2026-02-01", description="x"
    )
    body = {"allocation": line.pk, "amount": "5", "date": "2026-02-01", "description": "y"}
    readers = [
        person("plan@test.tl", "sector_planner", ministries["mpie"]),
        person("fin@test.tl", "financial_officer", ministries["moh"]),
        person("donor@test.tl", "donor_viewer", None),
    ]
    for user in readers:
        api_client.force_authenticate(user)
        assert api_client.post(COMMITMENTS, body, format="json").status_code in (400, 403)
        assert api_client.delete(f"{COMMITMENTS}{kept.pk}/").status_code in (403, 404)
    assert api_client.get(COMMITMENTS).data["results"] == []
    assert Commitment.objects.count() == 1 and not Expenditure.objects.exists()
