"""Investment project registry and implementation tracking (Spec §8.9)."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.budget.models import BudgetAllocation, Expenditure, FundingSource
from apps.proposals.models import ProgressReport, ProjectMilestone, ProjectProposal
from apps.proposals.schedule import schedule_status
from apps.workflow.engine import start_workflow
from apps.workflow.models import WorkflowState

TODAY = timezone.localdate()


def days(n):
    return TODAY + timedelta(days=n)


@pytest.fixture
def workflow(db):
    call_command("seed_workflows", verbosity=0)


def _project(ministry, code="PRJ-1", approved=True, **fields):
    project = ProjectProposal.objects.create(code=code, title="Road", ministry=ministry, **fields)
    start_workflow(project, "project_proposal")
    if approved:
        inst = project.instance
        inst.current_state = WorkflowState.objects.get(definition=inst.definition, code="approved")
        inst.save()
    return project


def _report(client, project, **fields):
    payload = {
        "project": project.id,
        "report_date": str(TODAY),
        "stage": "construction",
        "physical_progress": 30,
        "summary": "Works ongoing",
        **fields,
    }
    return client.post("/api/progress-reports/", payload, format="json")


# --- registry ------------------------------------------------------------------
@pytest.mark.django_db
def test_registry_lists_only_approved_projects(api_client, admin_user, ministries, workflow):
    _project(ministries["mpie"], "PRJ-A")
    _project(ministries["mpie"], "PRJ-D", approved=False)
    api_client.force_authenticate(admin_user)
    codes = [p["code"] for p in api_client.get("/api/projects/").data["results"]]
    assert codes == ["PRJ-A"]


@pytest.mark.django_db
def test_projects_cannot_be_created_or_deleted_here(api_client, admin_user, ministries, workflow):
    project = _project(ministries["mpie"])
    api_client.force_authenticate(admin_user)
    assert api_client.post("/api/projects/", {"code": "x"}, format="json").status_code == 405
    assert api_client.delete(f"/api/projects/{project.id}/").status_code == 405


@pytest.mark.django_db
def test_cost_figures_come_from_allocations_and_expenditures(
    api_client, admin_user, ministries, workflow
):
    project = _project(ministries["mpie"], estimated_cost=1000)
    fs = FundingSource.objects.create(code="gov", name="Government")
    a1 = BudgetAllocation.objects.create(
        title="A1", ministry=ministries["mpie"], fiscal_year=2026, amount=300, funding_source=fs,
        proposal=project,
    )
    a2 = BudgetAllocation.objects.create(
        title="A2", ministry=ministries["mpie"], fiscal_year=2027, amount=500, funding_source=fs,
        proposal=project,
    )
    for alloc, amounts in ((a1, (50, 70)), (a2, (100, 80))):
        for amount in amounts:
            Expenditure.objects.create(allocation=alloc, date=date(2026, 5, 1), amount=amount)
    Expenditure.objects.create(allocation=a2, date=date(2026, 5, 2), amount=999).delete()

    api_client.force_authenticate(admin_user)
    data = api_client.get(f"/api/projects/{project.id}/").data
    # Two allocations x two expenditures must not multiply each other.
    assert data["allocated"] == "800.00"
    assert data["spent"] == "300.00"
    assert data["financial_progress"] == 37.5


@pytest.mark.django_db
def test_financial_progress_falls_back_to_estimated_cost(api_client, admin_user, ministries, workflow):
    project = _project(ministries["mpie"], estimated_cost=2000)
    api_client.force_authenticate(admin_user)
    data = api_client.get(f"/api/projects/{project.id}/").data
    assert data["allocated"] == "0.00" and data["financial_progress"] == 0.0


@pytest.mark.django_db
def test_registry_query_count_is_flat(api_client, admin_user, ministries, workflow):
    api_client.force_authenticate(admin_user)
    _project(ministries["mpie"], "PRJ-0")
    api_client.get("/api/projects/")  # warm caches
    with CaptureQueriesContext(connection) as small:
        api_client.get("/api/projects/")
    for i in range(1, 6):
        p = _project(ministries["mpie"], f"PRJ-{i}")
        ProjectMilestone.objects.create(project=p, title="M", due_date=days(10))
    with CaptureQueriesContext(connection) as large:
        resp = api_client.get("/api/projects/")
    assert resp.data["count"] == 6
    assert len(large) == len(small)


# --- progress reports drive stage and physical progress --------------------------
@pytest.mark.django_db
def test_latest_report_sets_stage_and_progress(api_client, planner_user, ministries, workflow):
    project = _project(ministries["mpie"])
    api_client.force_authenticate(planner_user)
    assert _report(api_client, project, report_date=str(days(-30)), stage="design",
                   physical_progress=10).status_code == 201
    resp = _report(api_client, project, report_date=str(days(-1)), physical_progress=35)
    assert resp.status_code == 201, resp.data
    assert resp.data["recorded_by"] == planner_user.id

    # A back-dated report does not override the latest one.
    _report(api_client, project, report_date=str(days(-60)), stage="planning", physical_progress=2)
    project.refresh_from_db()
    assert (project.stage, project.physical_progress) == ("construction", 35)

    # Deleting the latest report falls back to the previous one.
    latest = project.progress_reports.order_by("-report_date").first()
    assert api_client.delete(f"/api/progress-reports/{latest.id}/").status_code == 204
    project.refresh_from_db()
    assert (project.stage, project.physical_progress) == ("design", 10)


@pytest.mark.django_db
def test_stage_cannot_be_set_directly(api_client, planner_user, ministries, workflow):
    project = _project(ministries["mpie"])
    api_client.force_authenticate(planner_user)
    resp = api_client.patch(
        f"/api/projects/{project.id}/", {"stage": "maintenance", "physical_progress": 99},
        format="json",
    )
    assert resp.status_code == 200
    project.refresh_from_db()
    assert project.stage == "" and project.physical_progress is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields,error",
    [
        ({"physical_progress": 101}, "physical_progress"),
        ({"report_date": str(days(1))}, "report_date"),
        ({"stage": "finished"}, "stage"),
    ],
)
def test_report_validation(api_client, planner_user, ministries, workflow, fields, error):
    project = _project(ministries["mpie"])
    api_client.force_authenticate(planner_user)
    resp = _report(api_client, project, **fields)
    assert resp.status_code == 400 and error in resp.data


@pytest.mark.django_db
def test_implementation_needs_an_approved_project(api_client, planner_user, ministries, workflow):
    draft = _project(ministries["mpie"], approved=False)
    api_client.force_authenticate(planner_user)
    resp = _report(api_client, draft)
    assert resp.status_code == 400 and "approved" in str(resp.data["project"])
    resp = api_client.post(
        "/api/project-milestones/",
        {"project": draft.id, "title": "M", "due_date": str(days(5))},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_report_cannot_move_to_another_project(api_client, planner_user, ministries, workflow):
    p1 = _project(ministries["mpie"], "PRJ-1")
    p2 = _project(ministries["mpie"], "PRJ-2")
    api_client.force_authenticate(planner_user)
    rid = _report(api_client, p1).data["id"]
    resp = api_client.patch(f"/api/progress-reports/{rid}/", {"project": p2.id}, format="json")
    assert resp.status_code == 400


# --- dates -----------------------------------------------------------------------
@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields,error",
    [
        ({"planned_start": str(days(10)), "planned_end": str(days(5))}, "planned_end"),
        ({"actual_start": str(days(3))}, "actual_start"),
        ({"actual_end": str(days(-1))}, "actual_start"),
    ],
)
def test_project_date_validation(api_client, me_user, ministries, workflow, fields, error):
    project = _project(ministries["mpie"])
    api_client.force_authenticate(me_user)
    resp = api_client.patch(f"/api/projects/{project.id}/", fields, format="json")
    assert resp.status_code == 400 and error in resp.data


@pytest.mark.django_db
def test_who_may_edit_project_dates(api_client, me_user, data_user, ministries, workflow):
    own = _project(ministries["mpie"], "PRJ-OWN")
    other = _project(ministries["moh"], "PRJ-MOH")
    body = {"planned_start": str(days(-10)), "planned_end": str(days(100))}

    api_client.force_authenticate(me_user)  # M&E officer: edit within own ministry
    assert api_client.patch(f"/api/projects/{own.id}/", body, format="json").status_code == 200
    assert api_client.patch(f"/api/projects/{other.id}/", body, format="json").status_code == 404

    api_client.force_authenticate(data_user)  # data provider: field reports only
    assert api_client.patch(f"/api/projects/{own.id}/", body, format="json").status_code == 403
    assert _report(api_client, own).status_code == 201


@pytest.mark.django_db
def test_date_changes_are_in_the_project_history(api_client, me_user, ministries, workflow):
    project = _project(ministries["mpie"])
    api_client.force_authenticate(me_user)
    api_client.patch(
        f"/api/projects/{project.id}/", {"planned_end": str(days(200)), "reason": "Rainy season"},
        format="json",
    )
    history = api_client.get(f"/api/projects/{project.id}/history/").data
    assert "planned_end" in history[0]["changes"]


# --- schedule status -----------------------------------------------------------------
def _p(**kw):
    base = dict(stage="construction", actual_start=days(-90), actual_end=None,
                planned_start=days(-100), planned_end=days(100), physical_progress=50)
    return SimpleNamespace(**{**base, **kw})


def _m(due, done=None):
    return ProjectMilestone(title="m", due_date=due, completed_on=done)


@pytest.mark.parametrize(
    "project,milestones,status,late",
    [
        (_p(), [], "on_track", 0),
        (_p(physical_progress=25), [], "at_risk", 0),  # expected 50, 25 points behind
        (_p(physical_progress=31), [], "on_track", 0),  # within the 20-point margin
        (_p(), [_m(days(-7))], "delayed", 7),  # overdue milestone
        (_p(), [_m(days(-7), done=days(-6))], "on_track", 0),  # done (late) is not overdue
        (_p(planned_end=days(-3)), [], "delayed", 3),
        (_p(actual_end=days(-1), planned_end=days(-5)), [], "completed", 4),
        (_p(stage="", actual_start=None, planned_start=days(5)), [], "not_started", 0),
        (_p(stage="", actual_start=None, planned_start=days(-5)), [], "delayed", 5),
    ],
)
def test_schedule_status(project, milestones, status, late):
    result = schedule_status(project, milestones, TODAY)
    assert result["status"] == status
    assert result["days_late"] == late


def test_stages_are_the_six_in_the_spec():
    # Guard against stage choices drifting from the spec's six stages.
    assert [c for c, _ in ProgressReport._meta.get_field("stage").choices] == [
        "planning", "design", "procurement", "construction", "implementation", "maintenance",
    ]


@pytest.mark.django_db
def test_evidence_documents_link_to_the_project(api_client, planner_user, ministries, workflow):
    from django.core.files.uploadedfile import SimpleUploadedFile

    project = _project(ministries["mpie"])
    other = _project(ministries["mpie"], "PRJ-2")
    api_client.force_authenticate(planner_user)

    def upload(entity_id, title):
        return api_client.post(
            "/api/documents/",
            {
                "title": title, "category": "evidence", "ministry": ministries["mpie"].id,
                "entity_type": "proposals.projectproposal", "entity_id": entity_id,
                "file": SimpleUploadedFile("site.jpg", b"\xff\xd8\xff", content_type="image/jpeg"),
            },
            format="multipart",
        )

    assert upload(project.id, "Site photo").status_code == 201
    assert upload(other.id, "Other photo").status_code == 201
    assert upload(999999, "Nowhere").status_code == 400

    resp = api_client.get(
        f"/api/documents/?entity_type=proposals.projectproposal&entity_id={project.id}"
    )
    assert [d["title"] for d in resp.data["results"]] == ["Site photo"]
