"""Budget figures that cannot be right are refused."""

from datetime import date, timedelta

import pytest

from apps.budget.models import BudgetAllocation, BudgetCeiling, FundingSource
from apps.planning.models import Program
from apps.proposals.models import ProjectProposal
from apps.workflow.engine import start_workflow

pytestmark = pytest.mark.django_db
ALLOCATIONS, SPENDING = "/api/budget-allocations/", "/api/expenditures/"


@pytest.fixture
def source():
    return FundingSource.objects.create(code="gov", name="Government")


@pytest.fixture
def post(api_client, finance_user, source):
    api_client.force_authenticate(finance_user)

    def send(**fields):
        body = {
            "title": "Roads", "ministry": finance_user.ministry_id, "fiscal_year": 2026,
            "amount": "100", "funding_source": source.pk, **fields,
        }
        return api_client.post(ALLOCATIONS, body, format="json")

    return send


@pytest.mark.parametrize("fields", [
    {"amount": "-5"}, {"amount": "0"}, {"fiscal_year": 26}, {"fiscal_year": 20266},
])
def test_impossible_amounts_and_years(post, fields):
    assert list(post(**fields).data) == list(fields)


def test_allocations_stay_under_the_ceiling(post, ministries, api_client):
    ceiling = BudgetCeiling.objects.create(ministry=ministries["mpie"], fiscal_year=2026, amount=150)
    first = post()
    assert first.status_code == 201
    assert "ceiling" in str(post().data["amount"])
    assert post(amount="50").status_code == 201
    assert post(fiscal_year=2027).status_code == 201
    url = f"{ALLOCATIONS}{first.data['id']}/"
    assert api_client.patch(url, {"amount": "101"}, format="json").status_code == 400
    assert api_client.patch(url, {"title": "Main roads"}, format="json").status_code == 200
    listed = api_client.get("/api/budget-ceilings/").data["results"]
    assert listed[0]["allocated"] == "150.00"
    # A deleted ceiling neither limits nor blocks a new one.
    ceiling.delete()
    assert post().status_code == 201
    BudgetCeiling.objects.create(ministry=ministries["mpie"], fiscal_year=2026, amount=900)


def test_spending_stays_inside_the_allocation(post, api_client):
    allocation = post().data["id"]

    def spend(amount, day="2026-02-01"):
        body = {"allocation": allocation, "amount": amount, "date": day}
        return api_client.post(SPENDING, body, format="json")

    first = spend("60")
    assert first.status_code == 201
    assert "amount" in spend("41").data
    assert "amount" in spend("-1").data
    assert "date" in spend("1", "2025-12-31").data
    assert "date" in spend("1", str(date.today() + timedelta(days=1))).data
    assert spend("40").status_code == 201
    url = f"{SPENDING}{first.data['id']}/"
    assert api_client.patch(url, {"amount": "61"}, format="json").status_code == 400
    assert api_client.patch(url, {"amount": "59"}, format="json").status_code == 200
    lower = api_client.patch(f"{ALLOCATIONS}{allocation}/", {"amount": "90"}, format="json")
    assert "spent" in str(lower.data["amount"])


def test_only_approved_proposals_of_the_ministry_get_a_budget(post, ministries, seeded_roles):
    from django.core.management import call_command

    call_command("seed_workflows", verbosity=0)
    proposal = ProjectProposal.objects.create(code="p1", title="P", ministry=ministries["mpie"])
    workflow = start_workflow(proposal, "project_proposal")
    assert "approved" in str(post(proposal=proposal.pk).data["proposal"])
    workflow.current_state = workflow.definition.states.get(is_approved=True)
    workflow.save()
    assert post(proposal=proposal.pk).status_code == 201


def test_records_of_other_ministries_cannot_be_linked(post, ministries, api_client, me_user):
    other = Program.objects.create(title="Health", ministry=ministries["moh"])
    assert "another ministry" in str(post(program=other.pk).data["program"])
    assert not BudgetAllocation.objects.exists()

    api_client.force_authenticate(me_user)
    body = {"code": "i1", "name": "I", "unit": "%", "program": other.pk}
    refused = api_client.post("/api/indicators/", body, format="json")
    assert refused.status_code == 400 and "does not exist" in str(refused.data["program"])
