"""Every cell of the role/permission matrix, through the real API endpoints.

EXPECTED below is written out independently of apps/rbac/matrix.py: it is the
matrix confirmed with the product owner, so these tests catch a drift in
either direction (too much or too little access).
"""

import itertools
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from apps.budget.models import (
    BudgetAllocation,
    BudgetCeiling,
    Commitment,
    Expenditure,
    FundingSource,
)
from apps.datacollection.models import IndicatorValue
from apps.documents.models import Document
from apps.indicators.models import Indicator
from apps.organization.models import Ministry
from apps.planning.models import GoalMilestone, GoalProgressUpdate, Program, StrategicGoal
from apps.proposals.models import ProgressReport, ProjectMilestone, ProjectProposal
from apps.rbac.models import Role
from apps.workflow.engine import start_workflow
from apps.workflow.models import WorkflowState

User = get_user_model()
ORIGIN = "http://localhost:3000"
N, M = "N", "M"

ROLES = [
    "system_admin", "mpie_planner", "sector_planner", "data_provider", "me_officer",
    "financial_officer", "reviewer", "approver", "donor_viewer", "auditor", "public_user",
]

# resource -> role -> (actions, scope, own_only). Roles not listed: read only
# (public_user: no access at all).
ADMINS = {"system_admin": ("CED", N, False), "mpie_planner": ("CED", N, False)}
EXPECTED = {
    "goal": {**ADMINS, "sector_planner": ("CE", M, False)},
    "program": {**ADMINS, "sector_planner": ("CE", M, False)},
    "indicator": {**ADMINS, "me_officer": ("CE", M, False)},
    "indicator_value": {**ADMINS, "data_provider": ("CED", M, False), "me_officer": ("CED", M, False)},
    "proposal": {**ADMINS, "sector_planner": ("CE", M, False), "data_provider": ("CE", M, True)},
    "budget_ceiling": {**ADMINS},
    "allocation": {**ADMINS, "financial_officer": ("CED", M, False)},
    "commitment": {**ADMINS, "financial_officer": ("CED", M, False)},
    "expenditure": {**ADMINS, "financial_officer": ("CED", M, False)},
    "document": {
        **ADMINS,
        "sector_planner": ("CED", M, False),
        "data_provider": ("CED", M, False),
        "me_officer": ("CED", M, False),
        "financial_officer": ("CED", M, False),
        "reviewer": ("C", M, False),
    },
    # Implementation of approved projects (project_monitoring)
    "milestone": {
        **ADMINS,
        "sector_planner": ("CED", M, False),
        "me_officer": ("CE", M, False),
        "data_provider": ("C", M, False),
    },
    "progress_report": {
        **ADMINS,
        "sector_planner": ("CED", M, False),
        "me_officer": ("CE", M, False),
        "data_provider": ("C", M, False),
    },
    # Milestones and progress updates of goals (goal_monitoring)
    "goal_milestone": {**ADMINS, "sector_planner": ("CED", M, False), "me_officer": ("CE", M, False)},
    "goal_update": {**ADMINS, "sector_planner": ("CED", M, False), "me_officer": ("CE", M, False)},
}


def _approved_project(code, ministry, author):
    project = ProjectProposal.objects.create(code=code, title="Built", ministry=ministry, created_by=author)
    start_workflow(project, "project_proposal")
    inst = project.instance
    inst.current_state = WorkflowState.objects.get(definition=inst.definition, code="approved")
    inst.save()
    return project

_seq = itertools.count(1)


@pytest.fixture
def world(db):
    """Two ministries with one record of every kind in each."""
    call_command("seed_roles", verbosity=0)
    call_command("seed_workflows", verbosity=0)
    own = Ministry.objects.create(code="mpie", name="MPIE")
    other = Ministry.objects.create(code="moh", name="Health")
    author = User.objects.create_user(email="author@test.tl", password="x-Pass-12345", ministry=own)
    fs = FundingSource.objects.create(code="gen", name="General State Budget")
    data = {"own": own, "other": other, "fs": fs, "author": author}
    for key, m in (("own", own), ("other", other)):
        goal = StrategicGoal.objects.create(title=f"Goal {key}", ministry=m, created_by=author)
        ind = Indicator.objects.create(code=f"ind-{key}", name="I", unit="%", ministry=m)
        alloc = BudgetAllocation.objects.create(
            title="A", ministry=m, fiscal_year=2026, amount=100, funding_source=fs
        )
        data[key] = {
            "ministry": m,
            "goal": goal,
            "program": Program.objects.create(title=f"Prog {key}", ministry=m, created_by=author),
            "indicator": ind,
            "indicator_value": IndicatorValue.objects.create(
                indicator=ind, period_year=2020, value=1, recorded_by=author
            ),
            "proposal": ProjectProposal.objects.create(
                code=f"prop-{key}", title="P", ministry=m, created_by=author
            ),
            "budget_ceiling": BudgetCeiling.objects.create(ministry=m, fiscal_year=2020, amount=1),
            "allocation": alloc,
            "commitment": Commitment.objects.create(
                allocation=alloc, date=date(2026, 1, 1), amount=1, description="x"
            ),
            "expenditure": Expenditure.objects.create(
                allocation=alloc, date=date(2026, 1, 1), amount=1, recorded_by=author
            ),
            "project": (project := _approved_project(f"proj-{key}", m, author)),
            "milestone": ProjectMilestone.objects.create(
                project=project, title="M", due_date=date(2027, 1, 1)
            ),
            "progress_report": ProgressReport.objects.create(
                project=project, report_date=date(2026, 1, 1), stage="design",
                physical_progress=5, summary="S", recorded_by=author,
            ),
            "goal_milestone": GoalMilestone.objects.create(goal=goal, title="M", due_date=date(2027, 1, 1)),
            "goal_update": GoalProgressUpdate.objects.create(
                goal=goal, report_date=date(2026, 1, 1), status="on_track", summary="S", recorded_by=author
            ),
            "document": Document.objects.create(title="D", ministry=m, uploaded_by=author)
            if hasattr(Document, "uploaded_by")
            else Document.objects.create(title="D", ministry=m),
        }
    return data


def _user(role, world):
    u = User.objects.create_user(
        email=f"{role}-{next(_seq)}@test.tl", password="x-Pass-12345", ministry=world["own"]["ministry"]
    )
    u.roles.add(Role.objects.get(code=role))
    return u


ENDPOINT = {
    "goal": "/api/strategic-goals/",
    "program": "/api/programs/",
    "indicator": "/api/indicators/",
    "indicator_value": "/api/indicator-values/",
    "proposal": "/api/project-proposals/",
    "budget_ceiling": "/api/budget-ceilings/",
    "allocation": "/api/budget-allocations/",
    "commitment": "/api/commitments/",
    "expenditure": "/api/expenditures/",
    "document": "/api/documents/",
    "milestone": "/api/project-milestones/",
    "progress_report": "/api/progress-reports/",
    "goal_milestone": "/api/goal-milestones/",
    "goal_update": "/api/goal-updates/",
}
EDIT_FIELD = {
    "goal": {"title": "Edited"},
    "program": {"title": "Edited"},
    "indicator": {"name": "Edited"},
    "indicator_value": {"value": "2", "reason": "matrix test"},  # edits need a reason
    "proposal": {"title": "Edited"},
    "budget_ceiling": {"amount": "5"},
    "allocation": {"title": "Edited"},
    "commitment": {"amount": "2"},
    "expenditure": {"amount": "2"},
    "document": {"title": "Edited"},
    "milestone": {"title": "Edited"},
    "progress_report": {"summary": "Edited"},
    "goal_milestone": {"title": "Edited"},
    "goal_update": {"summary": "Edited"},
}


def _create_payload(resource, world, side):
    """Payload creating a record in ``world[side]`` (own / other ministry)."""
    m = world[side]["ministry"].pk
    n = next(_seq)
    return {
        "goal": {"title": "New goal", "ministry": m},
        "program": {"title": "New program", "ministry": m},
        "indicator": {"code": f"new-{n}", "name": "New", "unit": "%", "ministry": m},
        "indicator_value": {
            "indicator": world[side]["indicator"].pk, "period_year": 2021 + n % 79, "value": "3"
        },
        "proposal": {"code": f"new-prop-{n}", "title": "New", "ministry": m},
        "budget_ceiling": {"ministry": m, "fiscal_year": 2021 + n % 79, "amount": "9"},
        "allocation": {
            "title": "New", "ministry": m, "fiscal_year": 2026, "amount": "5",
            "funding_source": world["fs"].pk,
        },
        "commitment": {
            "allocation": world[side]["allocation"].pk, "date": "2026-02-01", "amount": "1",
            "description": "x",
        },
        "expenditure": {"allocation": world[side]["allocation"].pk, "date": "2026-02-01", "amount": "1"},
        "milestone": {"project": world[side]["project"].pk, "title": "New", "due_date": "2027-03-01"},
        "progress_report": {
            "project": world[side]["project"].pk, "report_date": "2026-02-01",
            "stage": "design", "physical_progress": 10, "summary": "New",
        },
        "goal_milestone": {"goal": world[side]["goal"].pk, "title": "New", "due_date": "2027-03-01"},
        "goal_update": {
            "goal": world[side]["goal"].pk, "report_date": "2026-02-01", "status": "at_risk", "summary": "New",
        },
        "document": {
            "title": "New doc", "ministry": m,
            "file": SimpleUploadedFile("note.txt", b"hello", content_type="text/plain"),
        },
    }[resource]


def _post(client, resource, payload):
    fmt = "multipart" if resource == "document" else "json"
    return client.post(ENDPOINT[resource], payload, format=fmt, HTTP_ORIGIN=ORIGIN)


def _rule(resource, role):
    return EXPECTED[resource].get(role, ("", None, False))


CASES = [(res, role) for res in EXPECTED for role in ROLES]


@pytest.mark.django_db
@pytest.mark.parametrize("resource,role", CASES, ids=[f"{r}-{ro}" for r, ro in CASES])
def test_matrix_cell(api_client, world, resource, role):
    user = _user(role, world)
    api_client.force_authenticate(user)
    actions, scope, own_only = _rule(resource, role)
    url = ENDPOINT[resource]

    # --- read -----------------------------------------------------------------
    read = api_client.get(url)
    if role == "public_user":
        assert read.status_code == 403, "public_user must not read internal data"
    else:
        assert read.status_code == 200

    # --- create in own ministry -------------------------------------------------
    resp = _post(api_client, resource, _create_payload(resource, world, "own"))
    if "C" in actions:
        assert resp.status_code == 201, (resp.status_code, resp.data)
    else:
        assert resp.status_code == 403, (resp.status_code, getattr(resp, "data", None))

    # --- create in another ministry --------------------------------------------
    resp = _post(api_client, resource, _create_payload(resource, world, "other"))
    if "C" in actions and scope == N:
        assert resp.status_code == 201, (resp.status_code, resp.data)
    else:
        assert resp.status_code in (403, 400), (resp.status_code, getattr(resp, "data", None))
        if "C" in actions:  # refused for the ministry, never silently re-homed
            assert resp.status_code == 403

    # --- edit a record of own ministry created by someone else -----------------
    obj = world["own"][resource]
    resp = api_client.patch(f"{url}{obj.pk}/", EDIT_FIELD[resource], format="json", HTTP_ORIGIN=ORIGIN)
    if "E" in actions and not own_only:
        assert resp.status_code == 200, (resp.status_code, resp.data)
    else:
        assert resp.status_code == 403, (resp.status_code, getattr(resp, "data", None))

    # --- edit a record of another ministry -------------------------------------
    obj = world["other"][resource]
    resp = api_client.patch(f"{url}{obj.pk}/", EDIT_FIELD[resource], format="json", HTTP_ORIGIN=ORIGIN)
    if "E" in actions and scope == N:
        assert resp.status_code == 200, (resp.status_code, resp.data)
    else:
        # 404 when the user cannot even see it, 403 when visible but not editable
        assert resp.status_code in (403, 404), (resp.status_code, getattr(resp, "data", None))

    # --- delete a record of own ministry ----------------------------------------
    obj = world["own"][resource]
    resp = api_client.delete(f"{url}{obj.pk}/?reason=matrix+test", HTTP_ORIGIN=ORIGIN)
    if "D" in actions:
        assert resp.status_code == 204, (resp.status_code, getattr(resp, "data", None))
    else:
        assert resp.status_code == 403, (resp.status_code, getattr(resp, "data", None))


@pytest.mark.django_db
def test_data_provider_can_edit_own_proposal_only(api_client, world):
    user = _user("data_provider", world)
    api_client.force_authenticate(user)
    created = _post(api_client, "proposal", _create_payload("proposal", world, "own"))
    assert created.status_code == 201
    pid = created.data["id"]
    resp = api_client.patch(f"/api/project-proposals/{pid}/", {"title": "Mine"}, format="json", HTTP_ORIGIN=ORIGIN)
    assert resp.status_code == 200


@pytest.mark.django_db
def test_ministry_user_cannot_move_record_to_other_ministry(api_client, world):
    user = _user("sector_planner", world)
    api_client.force_authenticate(user)
    goal = world["own"]["goal"]
    resp = api_client.patch(
        f"/api/strategic-goals/{goal.pk}/", {"ministry": world["other"]["ministry"].pk},
        format="json", HTTP_ORIGIN=ORIGIN,
    )
    assert resp.status_code == 403
    goal.refresh_from_db()
    assert goal.ministry_id == world["own"]["ministry"].pk


@pytest.mark.django_db
def test_national_user_without_ministry_must_choose_one(api_client, world):
    user = User.objects.create_user(email="natl@test.tl", password="x-Pass-12345")
    user.roles.add(Role.objects.get(code="mpie_planner"))
    api_client.force_authenticate(user)
    resp = api_client.post("/api/strategic-goals/", {"title": "G"}, format="json", HTTP_ORIGIN=ORIGIN)
    assert resp.status_code == 400
    assert "ministry" in resp.data
    resp = api_client.post(
        "/api/strategic-goals/", {"title": "G", "ministry": world["other"]["ministry"].pk},
        format="json", HTTP_ORIGIN=ORIGIN,
    )
    assert resp.status_code == 201
    assert resp.data["ministry"] == world["other"]["ministry"].pk


@pytest.mark.django_db
def test_bulk_ingest_respects_matrix(api_client, world):
    """Offline sync / import path refuses read-only roles and other ministries."""
    for role, side, ok in [
        ("donor_viewer", "own", False),
        ("data_provider", "other", False),
        ("data_provider", "own", True),
    ]:
        user = _user(role, world)
        api_client.force_authenticate(user)
        rec = {"indicator": world[side]["indicator"].pk, "period_year": 2021 + next(_seq) % 79, "value": "1"}
        resp = api_client.post("/api/data-collection/sync/", {"records": [rec]}, format="json", HTTP_ORIGIN=ORIGIN)
        statuses = [r["status"] for r in resp.data.get("results", [])] if resp.status_code == 200 else []
        assert (statuses == ["created"]) is ok, (role, side, resp.status_code, getattr(resp, "data", None))


@pytest.mark.django_db
def test_auditor_reads_whole_audit_log_and_search_works(api_client, world):
    auditor = _user("auditor", world)
    api_client.force_authenticate(auditor)
    resp = api_client.get("/api/audit-logs/?search=author")
    assert resp.status_code == 200


@pytest.mark.django_db
def test_public_user_has_no_internal_access(api_client, world):
    user = _user("public_user", world)
    api_client.force_authenticate(user)
    for path in ["/api/dashboard/summary/", "/api/ministries/", "/api/reports/", "/api/me-progress/"]:
        assert api_client.get(path).status_code in (403, 404), path


@pytest.mark.django_db
@pytest.mark.parametrize("role", ROLES)
def test_me_reports_permissions_matching_matrix(api_client, world, role):
    """The UI hides actions using /me; it must say exactly what the server allows."""
    api_client.force_authenticate(_user(role, world))
    resp = api_client.get("/api/auth/me/")
    if role == "public_user":
        assert resp.status_code == 200  # own profile is always readable
    perms = resp.data["permissions"]
    mapping = {
        "goal": "planning", "program": "program", "indicator": "indicator",
        "indicator_value": "indicator_value", "proposal": "proposal",
        "budget_ceiling": "budget_config", "allocation": "budget_entry", "document": "document",
        "milestone": "project_monitoring", "progress_report": "project_monitoring",
        "goal_milestone": "goal_monitoring", "goal_update": "goal_monitoring",
    }
    scope_name = {N: "national", M: "ministry"}
    for res, key in mapping.items():
        actions, scope, own_only = _rule(res, role)
        for letter, action in (("C", "create"), ("E", "edit"), ("D", "delete")):
            expected = scope_name[scope] if letter in actions else None
            assert perms[key][action] == expected, (role, key, action)
        assert perms[key]["own_only"] == own_only
