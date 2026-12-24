"""Sorting the lists, and where a proposal or project is on the map."""

import pytest
from django.core.management import call_command

from apps.proposals.models import ProjectProposal
from apps.workflow.engine import start_workflow
from apps.workflow.models import WorkflowState

pytestmark = pytest.mark.django_db


@pytest.fixture
def make(ministries):
    call_command("seed_workflows", verbosity=0)

    def _make(code, state="draft", **fields):
        p = ProjectProposal.objects.create(
            code=code, title=f"Road {code}", ministry=ministries["mpie"], **fields
        )
        start_workflow(p, "project_proposal")
        inst = p.instance
        inst.current_state = WorkflowState.objects.get(definition=inst.definition, code=state)
        inst.save()
        return p

    return _make


@pytest.fixture
def client(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    return api_client


def codes(client, query):
    response = client.get(f"/api/project-proposals/?{query}")
    assert response.status_code == 200
    return [p["code"] for p in response.data["results"]]


def test_empty_values_are_last_in_both_directions(client, make):
    make("A", estimated_cost=5)
    make("B")
    make("C", estimated_cost=9)
    assert codes(client, "ordering=estimated_cost") == ["A", "C", "B"]
    assert codes(client, "ordering=-estimated_cost") == ["C", "A", "B"]


def test_status_follows_the_workflow(client, make):
    make("A", "approved")
    make("B", "draft")
    make("C", "technical_review")
    assert codes(client, "ordering=status") == ["B", "C", "A"]
    assert codes(client, "ordering=-status&year=2000") == []


def test_equal_values_keep_their_place_between_pages(client, make):
    for n in range(6):
        make(f"P{n}")
    pages = [codes(client, f"ordering=ministry__name&page_size=2&page={n}") for n in (1, 2, 3)]
    assert sum(pages, []) == [f"P{n}" for n in range(6)]


@pytest.mark.parametrize(
    "path, fields",
    [
        ("budget-allocations", ["title", "ministry__name", "fiscal_year", "funding_source__name", "amount"]),
        ("indicators", ["code", "name", "unit", "ministry__name"]),
        ("strategic-goals", ["title", "framework", "ministry__name", "status", "target_year"]),
        ("portal/users", ["full_name", "ministry__name", "is_active"]),
    ],
)
def test_the_columns_of_the_other_lists_can_be_sorted(client, path, fields):
    for field in fields:
        assert client.get(f"/api/{path}/?ordering=-{field}").status_code == 200


def test_a_location_needs_both_coordinates(client, make):
    url = f"/api/project-proposals/{make('A').pk}/"
    assert client.patch(url, {"latitude": -8.5}, format="json").status_code == 400
    place = {"latitude": -8.5, "longitude": 125.5}
    assert client.patch(url, place, format="json").status_code == 200
    assert client.patch(url, {"longitude": None}, format="json").status_code == 400
    assert client.patch(url, dict.fromkeys(place), format="json").status_code == 200


def test_a_project_gets_a_missing_location_once(client, make):
    url = f"/api/projects/{make('A', 'approved').pk}/"
    place = {"latitude": -8.5, "longitude": 125.5}
    assert client.patch(url, {"latitude": -8.5}, format="json").status_code == 400
    assert client.patch(url, {"latitude": 95, "longitude": 125}, format="json").status_code == 400
    assert client.patch(url, place, format="json").status_code == 200
    assert client.patch(url, {**place, "latitude": -9}, format="json").status_code == 400
    # Its dates can still be changed.
    assert client.patch(url, {"planned_start": "2026-01-05"}, format="json").status_code == 200
