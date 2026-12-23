import pytest

from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.planning.models import StrategicGoal


@pytest.mark.django_db
def test_dashboard_requires_auth(api_client):
    assert api_client.get("/api/dashboard/summary/").status_code == 401


@pytest.mark.django_db
def test_dashboard_counts_scoped_to_ministry(api_client, planner_user, ministries):
    StrategicGoal.objects.create(title="MPIE goal", ministry=ministries["mpie"])
    StrategicGoal.objects.create(title="MoH goal", ministry=ministries["moh"])
    Indicator.objects.create(code="I1", name="A", unit="%", ministry=ministries["mpie"])

    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/dashboard/summary/")
    assert resp.status_code == 200
    # planner is MPIE-scoped -> sees only MPIE records
    assert resp.data["counts"]["strategic_goals"] == 1
    assert resp.data["counts"]["indicators"] == 1
    assert "budget" in resp.data
    assert "proposals_by_state" in resp.data


@pytest.mark.django_db
def test_dashboard_national_scope_sees_all(api_client, admin_user, ministries):
    StrategicGoal.objects.create(title="MPIE goal", ministry=ministries["mpie"])
    StrategicGoal.objects.create(title="MoH goal", ministry=ministries["moh"])

    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/dashboard/summary/")
    assert resp.status_code == 200
    assert resp.data["counts"]["strategic_goals"] == 2


@pytest.mark.django_db
def test_dashboard_phases_and_actions(api_client, planner_user, ministries):
    Indicator.objects.create(code="I1", name="A", unit="%", ministry=ministries["mpie"])
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/dashboard/summary/")
    assert resp.status_code == 200
    phases = resp.data["phases"]
    assert set(phases) == {
        "planning",
        "approval",
        "allocation",
        "implementation",
        "monitoring",
        "evaluation",
    }
    assert phases["planning"]["indicators"] == 1
    assert phases["implementation"]["available"] is False
    # one indicator with no actual -> a 'missing_actuals' action surfaces
    actions = {a["key"] for a in resp.data["actions"]}
    assert "missing_actuals" in actions


@pytest.mark.django_db
def test_framework_goals_with_data_counts(
    api_client, admin_user, planner_user, ministries, django_assert_max_num_queries
):
    for n, ministry in enumerate(ministries.values()):
        for m in range(3):
            goal = StrategicGoal.objects.create(
                framework="mtp", code=f"MTP-{n}{m}", title="Goal", ministry=ministry
            )
            for k in range(2):
                indicator = Indicator.objects.create(
                    code=f"I-{n}{m}{k}", name="Indicator", goal=goal, ministry=ministry
                )
            IndicatorValue.objects.create(indicator=indicator, period_year=2025, value=1)
    api_client.force_authenticate(admin_user)
    with django_assert_max_num_queries(6):
        goals = api_client.get("/api/dashboard/goals/?framework=mtp").data["goals"]
    assert {(g["indicator_count"], g["with_data"]) for g in goals} == {(2, 1)}
    national = len(goals)
    api_client.force_authenticate(planner_user)
    assert len(api_client.get("/api/dashboard/goals/?framework=mtp").data["goals"]) == 3 < national
    assert api_client.get("/api/dashboard/goals/?framework=x").status_code == 400
