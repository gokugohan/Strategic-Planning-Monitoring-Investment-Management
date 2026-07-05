import pytest

from apps.planning.models import StrategicGoal


@pytest.mark.django_db
def test_national_scope_user_sees_all_goals(api_client, admin_user, ministries):
    StrategicGoal.objects.create(title="MPIE goal", ministry=ministries["mpie"])
    StrategicGoal.objects.create(title="MoH goal", ministry=ministries["moh"])

    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/strategic-goals/")
    assert resp.status_code == 200
    assert resp.data["count"] == 2


@pytest.mark.django_db
def test_ministry_scoped_user_sees_only_own_ministry(api_client, planner_user, ministries):
    StrategicGoal.objects.create(title="MPIE goal", ministry=ministries["mpie"])
    StrategicGoal.objects.create(title="MoH goal", ministry=ministries["moh"])

    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/strategic-goals/")
    assert resp.status_code == 200
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["title"] == "MPIE goal"


@pytest.mark.django_db
def test_create_goal_sets_created_by(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = api_client.post(
        "/api/strategic-goals/",
        {
            "title": "New strategic goal",
            "ministry": ministries["mpie"].id,
            "framework": "sdp",
            "status": "draft",
            "target_year": 2030,
        },
        format="json",
    )
    assert resp.status_code == 201, resp.data
    goal = StrategicGoal.objects.get(id=resp.data["id"])
    assert goal.created_by == planner_user


@pytest.mark.django_db
def test_anonymous_cannot_list_goals(api_client):
    assert api_client.get("/api/strategic-goals/").status_code == 401
