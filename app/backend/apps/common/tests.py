import pytest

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
