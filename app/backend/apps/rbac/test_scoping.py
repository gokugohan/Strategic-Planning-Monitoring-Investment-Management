"""Data limits of development partners and of accounts with a municipality."""

import datetime

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db.models import ProtectedError
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.budget.models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource
from apps.common.models import AuditLog
from apps.datacollection.models import IndicatorValue
from apps.documents.models import Document
from apps.indicators.models import Indicator
from apps.organization.models import Municipality
from apps.planning.models import Objective, Outcome, Program, StrategicGoal
from apps.proposals.models import ProjectMilestone, ProjectProposal
from apps.rbac.models import Role
from apps.workflow.engine import start_workflow
from apps.workflow.models import WorkflowDefinition, WorkflowState

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def person(email, role, ministry=None, region=None):
    user = User.objects.create_user(
        email=email, password="pass12345", ministry=ministry, region=region
    )
    user.roles.add(Role.objects.get(code=role))
    return user


def rows(client, url):
    response = client.get(url)
    assert response.status_code == 200, (url, response.data)
    data = response.data
    return data["results"] if isinstance(data, dict) else data


@pytest.fixture
def workflow(db):
    call_command("seed_workflows")
    return WorkflowDefinition.objects.get(code="project-proposal-approval")


@pytest.fixture
def world(seeded_roles, ministries, workflow):
    """The same small plan twice: "a" funded by UNDP in Dili, "b" by the
    government in Baucau, each with a budget line of 100 and spending of 40."""
    from types import SimpleNamespace

    undp = FundingSource.objects.create(code="undp", name="UNDP", source_type="donor")
    gov = FundingSource.objects.create(code="gov", name="State budget")
    places = {
        "a": Municipality.objects.create(code="dili", name="Dili"),
        "b": Municipality.objects.create(code="baucau", name="Baucau"),
    }
    out = SimpleNamespace(undp=undp, gov=gov, places=places)
    approved = WorkflowState.objects.get(definition=workflow, code="approved")
    for key, source in (("a", undp), ("b", gov)):
        ministry = ministries["mpie" if key == "a" else "moh"]
        goal = StrategicGoal.objects.create(
            code=f"G-{key}", title=f"Goal {key}", framework="sdp", ministry=ministry
        )
        outcome = Outcome.objects.create(goal=goal, title=f"Outcome {key}", ministry=ministry)
        objective = Objective.objects.create(outcome=outcome, title=f"Obj {key}", ministry=ministry)
        program = Program.objects.create(
            objective=objective, title=f"Programme {key}", ministry=ministry, budget_ceiling=900
        )
        indicator = Indicator.objects.create(
            code=f"I-{key}", name=f"Indicator {key}", unit="people", ministry=ministry,
            program=program, goal=goal, baseline_value=0, target_value=100,
        )
        for place in places.values():
            IndicatorValue.objects.create(
                indicator=indicator, period_year=2025, dimension="municipality",
                category=place.code, value=5, status="approved",
            )
        IndicatorValue.objects.create(
            indicator=indicator, period_year=2025, value=10, status="approved",
            review_comment="Between us",
        )
        IndicatorValue.objects.create(
            indicator=indicator, period_year=2024, value=8, status="pending"
        )
        project = ProjectProposal.objects.create(
            code=f"P-{key}", title=f"Project {key}", ministry=ministry, municipality=places[key],
            program=program, priority_score=77, feasibility_notes="Internal", estimated_cost=500,
            latitude=-8.5, longitude=125.5,
        )
        instance = start_workflow(project, "project_proposal")
        instance.current_state = approved
        instance.save()
        ProjectMilestone.objects.create(
            project=project, title="Start", stage="planning", due_date=datetime.date(2026, 1, 1)
        )
        line = BudgetAllocation.objects.create(
            title=f"Line {key}", ministry=ministry, fiscal_year=2026, amount=100,
            funding_source=source, proposal=project, program=program,
        )
        Expenditure.objects.create(allocation=line, date=datetime.date(2026, 1, 5), amount=40)
        BudgetCeiling.objects.create(ministry=ministry, fiscal_year=2026, amount=1000)
        for record in (project, line, goal, None):
            Document.objects.create(
                title=f"Doc {record or key}", ministry=ministry,
                content_type=record and ContentType.objects.get_for_model(record),
                object_id=record and record.pk,
            )
        for name, value in dict(
            goal=goal, program=program, indicator=indicator, project=project, line=line
        ).items():
            setattr(out, f"{name}_{key}", value)
    return out


@pytest.fixture
def donor(world):
    user = person("donor@test.tl", "donor_viewer")
    user.funding_sources.add(world.undp)
    return user


LISTS = {
    "/api/project-proposals/": "project",
    "/api/projects/": "project",
    "/api/budget-allocations/": "line",
    "/api/programs/": "program",
    "/api/indicators/": "indicator",
    "/api/strategic-goals/": "goal",
}


@pytest.mark.parametrize("url", LISTS)
def test_a_partner_reads_only_what_it_funds(url, donor, world):
    kind = LISTS[url]
    client = client_for(donor)
    assert [r["id"] for r in rows(client, url)] == [getattr(world, f"{kind}_a").pk]
    assert client.get(f"{url}{getattr(world, f'{kind}_b').pk}/").status_code == 404


def test_a_partner_without_a_source_reads_nothing(world):
    client = client_for(person("new@test.tl", "donor_viewer"))
    for url in (
        *LISTS, "/api/outcomes/", "/api/objectives/", "/api/budget-ceilings/",
        "/api/expenditures/", "/api/documents/", "/api/project-milestones/",
        "/api/progress-reports/", "/api/indicator-values/", "/api/goal-milestones/",
        "/api/goal-updates/", "/api/funding-sources/", "/api/me-progress/",
        "/api/budget-allocations/summary/",
    ):
        assert rows(client, url) == [], url
    summary = client.get("/api/dashboard/summary/").data
    assert set(summary["counts"].values()) == {0}
    assert summary["budget"]["allocated"] == "0"
    assert client.get("/api/project-proposals/geojson/").data["features"] == []


def test_a_ministry_on_a_partner_account_opens_nothing(world, ministries):
    user = person("m@test.tl", "donor_viewer", ministries["moh"])
    assert rows(client_for(user), "/api/project-proposals/") == []


def test_a_partner_with_a_ministry_role_reads_both(world, donor, ministries):
    donor.ministry = ministries["moh"]
    donor.save()
    donor.roles.add(Role.objects.get(code="sector_planner"))
    client = client_for(User.objects.get(pk=donor.pk))
    found = {r["code"]: r for r in rows(client, "/api/project-proposals/")}
    assert set(found) == {"P-a", "P-b"}
    # Internal remarks only for the ministry it works in.
    assert found["P-a"]["feasibility_notes"] is None and found["P-b"]["feasibility_notes"]


def test_unapproved_and_shared_projects(world, donor, workflow):
    # A second line, from another source, on the partner's project.
    BudgetAllocation.objects.create(
        title="State share", ministry=world.project_a.ministry, fiscal_year=2026, amount=900,
        funding_source=world.gov, proposal=world.project_a,
    )
    client = client_for(donor)
    [project] = rows(client, "/api/projects/")
    assert (project["allocated"], project["spent"]) == ("100.00", "40.00")
    summary = client.get("/api/dashboard/summary/").data["budget"]
    assert (summary["allocated"], summary["spent"]) == ("100.00", "40.00")
    # Back in review: no longer a funded project.
    instance = world.project_a.instance
    instance.current_state = WorkflowState.objects.get(definition=workflow, code="submitted")
    instance.save()
    assert rows(client, "/api/project-proposals/") == []


def test_what_stays_internal_for_a_partner(world, donor):
    client = client_for(donor)
    proposal = client.get(f"/api/project-proposals/{world.project_a.pk}/").data
    assert proposal["priority_score"] is None and proposal["feasibility_notes"] is None
    for url in (f"/api/project-proposals/{world.project_a.pk}", f"/api/projects/{world.project_a.pk}",
                f"/api/indicators/{world.indicator_a.pk}"):
        assert client.get(f"{url}/history/").status_code == 403, url
    values = rows(client, "/api/indicator-values/")
    assert {v["period_year"] for v in values} == {2025}  # 2024 is not approved
    assert {v["review_comment"] for v in values} == {""}
    assert {d["title"] for d in rows(client, "/api/documents/")} == {
        f"Doc {world.project_a}", f"Doc {world.line_a}"
    }
    assert rows(client, "/api/budget-ceilings/") == []
    [programme] = [
        p for s in client.get("/api/dashboard/programmes/?year=2026").data["sectors"]
        for p in s["programmes"]
    ]
    assert programme["title"] == "Programme a" and programme["budget_ceiling"] is None


@pytest.mark.parametrize(
    "report", ["project-proposals", "budget-execution", "indicators-progress", "strategic-goals"]
)
def test_exports_follow_the_same_limit(report, world, donor):
    body = client_for(donor).get(f"/api/reports/{report}/export/?fmt=json").content.decode()
    assert "MOH" not in body and "P-b" not in body and "I-b" not in body and "Goal b" not in body
    assert "77" not in body


def test_a_partner_cannot_write(world, donor):
    client = client_for(donor)
    assert client.patch(f"/api/project-proposals/{world.project_a.pk}/", {"title": "x"}).status_code == 403
    assert client.post("/api/expenditures/", {}).status_code == 403


def test_the_chain_of_a_shared_goal_shows_only_the_funded_part(world, donor):
    Outcome.objects.create(
        goal=world.goal_a, title="Other outcome", ministry=world.goal_b.ministry
    )
    client = client_for(donor)
    chain = client.get(f"/api/strategic-goals/{world.goal_a.pk}/overview/").data
    assert [o["title"] for o in chain["chain"]] == ["Outcome a"]
    assert chain["monitoring_visible"] is False
    assert "Other outcome" not in str(client.get("/api/strategic-goals/results_chain/").data)


def test_administrators_link_the_sources_and_it_is_logged(world, admin_user):
    user = person("new@test.tl", "donor_viewer")
    client = client_for(admin_user)
    response = client.patch(
        f"/api/portal/users/{user.pk}/", {"funding_sources": [world.undp.pk]}, format="json"
    )
    assert response.status_code == 200 and response.data["funding_sources"] == [world.undp.pk]
    entry = AuditLog.objects.filter(entity="accounts.User.funding_sources").first()
    assert entry.changes == {"funding_sources": {"added": ["UNDP"]}}
    assert client_for(user).get("/api/auth/me/").data["funding_source_names"] == ["UNDP"]


# --- municipality -------------------------------------------------------------


@pytest.fixture
def local(world, ministries):
    """A planner of MPIE limited to Dili; project "a" is there."""
    return person("dili@test.tl", "sector_planner", ministries["mpie"], world.places["a"])


def test_reading_is_limited_to_the_municipality(world, ministries):
    national = person("dili@test.tl", "auditor", None, world.places["a"])
    client = client_for(national)
    for url in ("/api/project-proposals/", "/api/projects/", "/api/budget-allocations/"):
        assert len(rows(client, url)) == 1, url
    assert len(rows(client, "/api/expenditures/")) == 1
    assert len(rows(client, "/api/project-milestones/")) == 1
    assert client.get(f"/api/project-proposals/{world.project_b.pk}/").status_code == 404
    values = rows(client, "/api/indicator-values/")
    assert {v["category"] for v in values} == {"dili", ""}
    # Plans of the country stay readable.
    assert len(rows(client, "/api/strategic-goals/")) == 2
    titles = {d["title"] for d in rows(client, "/api/documents/")}
    assert f"Doc {world.project_a}" in titles and f"Doc {world.project_b}" not in titles
    assert "baucau" not in client.get("/api/reports/indicator-values/export/?fmt=json").content.decode()
    budget = client.get("/api/dashboard/summary/").data["budget"]
    assert budget["allocated"] == "100.00"


def test_writing_is_limited_to_the_municipality(world, local):
    client = client_for(local)
    new = {"code": "NEW-1", "title": "School", "description": "x"}
    created = client.post("/api/project-proposals/", new, format="json")
    assert created.status_code == 201 and created.data["municipality"] == world.places["a"].pk
    other = {**new, "code": "NEW-2", "municipality": world.places["b"].pk}
    assert client.post("/api/project-proposals/", other, format="json").status_code == 403
    moved = client.patch(
        f"/api/project-proposals/{created.data['id']}/",
        {"municipality": world.places["b"].pk}, format="json",
    )
    assert moved.status_code == 403
    # Ministry-wide records: read-only.
    goal = client.patch(f"/api/strategic-goals/{world.goal_a.pk}/", {"title": "x"}, format="json")
    assert goal.status_code == 403
    me = client.get("/api/auth/me/").data
    assert me["permissions"]["planning"]["edit"] is None and me["region_code"] == "dili"


def test_indicator_values_only_for_the_own_municipality(world, ministries):
    user = person("d@test.tl", "data_provider", ministries["mpie"], world.places["a"])
    client = client_for(user)
    value = {"indicator": world.indicator_a.pk, "period_year": 2023, "value": 3}
    own = {**value, "dimension": "municipality", "category": "dili"}
    other = {**value, "dimension": "municipality", "category": "baucau"}
    Indicator.objects.update(disaggregations=["municipality"])
    assert client.post("/api/indicator-values/", own, format="json").status_code == 201
    assert client.post("/api/indicator-values/", other, format="json").status_code == 403
    assert client.post("/api/indicator-values/", value, format="json").status_code == 403
    synced = client.post("/api/data-collection/sync/", {"records": [other, value]}, format="json").data
    assert synced["counts"] == {"created": 0, "duplicate": 0, "error": 2}


def test_budget_lines_and_documents_need_a_local_project(world, ministries):
    user = person("f@test.tl", "financial_officer", ministries["mpie"], world.places["a"])
    client = client_for(user)
    line = {
        "title": "More", "ministry": ministries["mpie"].pk, "fiscal_year": 2026, "amount": 10,
        "funding_source": world.gov.pk,
    }
    assert client.post("/api/budget-allocations/", line, format="json").status_code == 403
    line["proposal"] = world.project_a.pk
    assert client.post("/api/budget-allocations/", line, format="json").status_code == 201


def test_system_administrators_are_never_limited(world):
    user = person("adm@test.tl", "system_admin", None, world.places["a"])
    assert len(rows(client_for(user), "/api/project-proposals/")) == 2


def test_a_municipality_in_use_cannot_be_removed(world, local):
    with pytest.raises(ProtectedError):
        Municipality._base_manager.filter(code="dili").delete()
