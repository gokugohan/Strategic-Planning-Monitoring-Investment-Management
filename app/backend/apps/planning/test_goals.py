"""Goal detail: responsible institutions, milestones, progress updates (TOR
Mid-Term Goals and Goal Detail modules)."""

from datetime import date, timedelta

import pytest

from apps.accounts.models import User
from apps.indicators.models import Indicator
from apps.planning.models import GoalMilestone, Objective, Outcome, Program, StrategicGoal
from apps.rbac.models import Role

pytestmark = pytest.mark.django_db
TODAY = date.today()


@pytest.fixture
def goal(ministries, admin_user):
    return StrategicGoal.objects.create(
        title="Universal health coverage", ministry=ministries["mpie"], framework="mtp",
        target_year=2030, created_by=admin_user,
    )


@pytest.fixture
def moh_planner(seeded_roles, ministries):
    user = User.objects.create_user(email="moh-planner@test.tl", password="pass12345", ministry=ministries["moh"])
    user.roles.add(Role.objects.get(code="sector_planner"))
    return user


def test_supporting_ministries_and_partners(api_client, planner_user, goal, ministries):
    api_client.force_authenticate(planner_user)
    resp = api_client.patch(
        f"/api/strategic-goals/{goal.pk}/",
        {"supporting_ministries": [ministries["moh"].pk, ministries["mpie"].pk], "other_institutions": "UNDP"},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    # The lead is not listed again as a supporting ministry.
    assert resp.data["supporting_ministries"] == [ministries["moh"].pk]
    assert resp.data["supporting_ministry_names"] == ["Ministry of Health"]
    assert resp.data["other_institutions"] == "UNDP"


def test_supporting_ministry_reads_but_does_not_write(api_client, moh_planner, goal, ministries):
    api_client.force_authenticate(moh_planner)
    assert api_client.get(f"/api/strategic-goals/{goal.pk}/").status_code == 404
    goal.supporting_ministries.add(ministries["moh"])
    assert api_client.get(f"/api/strategic-goals/{goal.pk}/").status_code == 200
    assert goal.pk in [g["id"] for g in api_client.get("/api/strategic-goals/").data["results"]]
    overview = api_client.get(f"/api/strategic-goals/{goal.pk}/overview/").data
    assert overview["can_edit"] is False and overview["can_monitor"] is False
    GoalMilestone.objects.create(goal=goal, title="Shared", due_date=TODAY)
    assert len(api_client.get(f"/api/goal-milestones/?goal={goal.pk}").data["results"]) == 1
    assert api_client.patch(f"/api/strategic-goals/{goal.pk}/", {"title": "x"}, format="json").status_code == 403
    new = {"goal": goal.pk, "title": "Mine", "due_date": str(TODAY)}
    assert api_client.post("/api/goal-milestones/", new, format="json").status_code == 403


def test_milestone_completion_and_overdue(api_client, planner_user, goal):
    api_client.force_authenticate(planner_user)
    late = api_client.post(
        "/api/goal-milestones/",
        {"goal": goal.pk, "title": "Law passed", "due_date": str(TODAY - timedelta(days=3))},
        format="json",
    ).data
    assert late["overdue"] is True and late["status"] == "planned"
    assert late["responsible_name"] == "MPIE"  # the goal's lead when none is chosen
    done = api_client.patch(f"/api/goal-milestones/{late['id']}/", {"status": "completed"}, format="json").data
    assert (done["completed_on"], done["overdue"]) == (str(TODAY), False)
    reopened = api_client.patch(f"/api/goal-milestones/{late['id']}/", {"status": "in_progress"}, format="json").data
    assert reopened["completed_on"] is None
    future = api_client.patch(
        f"/api/goal-milestones/{late['id']}/",
        {"status": "completed", "completed_on": str(TODAY + timedelta(days=1))},
        format="json",
    )
    assert future.status_code == 400


def test_progress_updates_set_goal_status(api_client, planner_user, goal):
    api_client.force_authenticate(planner_user)

    def post(day, status):
        return api_client.post(
            "/api/goal-updates/",
            {"goal": goal.pk, "report_date": str(day), "status": status, "summary": "Where it stands"},
            format="json",
        )

    assert post(TODAY - timedelta(days=30), "on_track").status_code == 201
    newest = post(TODAY, "at_risk").data
    assert newest["recorded_by_name"]
    post(TODAY - timedelta(days=60), "delayed")  # older: does not win
    goal.refresh_from_db()
    assert goal.status == "at_risk"
    api_client.delete(f"/api/goal-updates/{newest['id']}/")
    goal.refresh_from_db()
    assert goal.status == "on_track"
    assert post(TODAY, "draft").status_code == 400
    assert post(TODAY + timedelta(days=1), "on_track").status_code == 400


def test_overview_brings_the_goal_together(api_client, admin_user, goal, ministries):
    outcome = Outcome.objects.create(goal=goal, title="Clinics reach all", ministry=ministries["mpie"])
    objective = Objective.objects.create(outcome=outcome, title="Build 20 clinics", ministry=ministries["mpie"])
    programme = Program.objects.create(title="Clinic build", objective=objective, ministry=ministries["mpie"])
    Indicator.objects.create(code="DIRECT", name="Direct", unit="%", ministry=ministries["mpie"], goal=goal)
    Indicator.objects.create(code="VIA-PROG", name="Via", unit="%", ministry=ministries["moh"], program=programme)
    Indicator.objects.create(code="OTHER", name="Other", unit="%", ministry=ministries["mpie"])
    GoalMilestone.objects.create(goal=goal, title="Done", due_date=TODAY, status="completed", completed_on=TODAY)
    GoalMilestone.objects.create(goal=goal, title="Late", due_date=TODAY - timedelta(days=1))
    GoalMilestone.objects.create(goal=goal, title="Next", due_date=TODAY + timedelta(days=9))
    api_client.force_authenticate(admin_user)
    data = api_client.get(f"/api/strategic-goals/{goal.pk}/overview/").data
    assert [i["code"] for i in data["indicators"]] == ["DIRECT", "VIA-PROG"]
    assert data["chain"][0]["objectives"][0]["programmes"] == [{"id": programme.pk, "title": "Clinic build"}]
    assert {k: data["milestones"][k] for k in ("total", "completed", "overdue")} == {
        "total": 3, "completed": 1, "overdue": 1,
    }
    assert data["milestones"]["next_due"]["title"] == "Late"
    assert data["can_edit"] and data["can_monitor"] and data["latest_update"] is None


def test_supporting_ministry_reads_goal_documents_but_cannot_change_them(api_client, goal, ministries, moh_planner):
    from django.contrib.contenttypes.models import ContentType
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.documents.models import Document

    doc = Document.objects.create(
        title="Revenue strategy", ministry=ministries["mpie"],
        content_type=ContentType.objects.get_for_model(StrategicGoal), object_id=goal.pk,
    )
    other = Document.objects.create(title="Unrelated MPIE file", ministry=ministries["mpie"])
    url = f"/api/documents/?entity_type=planning.strategicgoal&entity_id={goal.pk}"
    api_client.force_authenticate(moh_planner)
    assert api_client.get(url).data["count"] == 0  # not supporting yet

    goal.supporting_ministries.add(ministries["moh"])
    assert [d["id"] for d in api_client.get(url).data["results"]] == [doc.pk]
    assert api_client.get(f"/api/documents/{doc.pk}/").status_code == 200
    assert api_client.get(f"/api/documents/{other.pk}/").status_code == 404
    # Reading is shared; changing stays with the lead ministry (writes use the
    # ministry scope, so the document is simply not found for them).
    assert api_client.patch(f"/api/documents/{doc.pk}/", {"title": "x"}, format="json").status_code == 404
    assert api_client.delete(f"/api/documents/{doc.pk}/").status_code == 404
    new_version = {"file": SimpleUploadedFile("v2.pdf", b"%PDF-1.4", content_type="application/pdf")}
    assert api_client.post(f"/api/documents/{doc.pk}/versions/", new_version, format="multipart").status_code == 404
    doc.refresh_from_db()
    assert (doc.title, doc.is_deleted, doc.versions.count()) == ("Revenue strategy", False, 0)
