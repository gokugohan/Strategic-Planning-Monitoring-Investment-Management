"""Regression tests for N+1 queries on list endpoints.

Each test measures an endpoint with a small and a larger data set and asserts the
number of SQL queries does not grow with the number of rows.
"""

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.planning.models import Objective, Outcome, Program, StrategicGoal
from apps.rbac.models import Role


def _count_queries(client, path):
    with CaptureQueriesContext(connection) as ctx:
        resp = client.get(path)
    assert resp.status_code == 200, resp.content
    return len(ctx), resp


def _add_goals(ministry, start, n):
    for i in range(start, start + n):
        goal = StrategicGoal.objects.create(title=f"Goal {i}", ministry=ministry)
        outcome = Outcome.objects.create(title=f"Outcome {i}", goal=goal, ministry=ministry)
        objective = Objective.objects.create(
            title=f"Objective {i}", outcome=outcome, ministry=ministry
        )
        Program.objects.create(title=f"Program {i}", objective=objective, ministry=ministry)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path", ["/api/strategic-goals/", "/api/strategic-goals/results_chain/"]
)
def test_goal_endpoints_do_not_query_per_row(api_client, admin_user, ministries, path):
    api_client.force_authenticate(admin_user)
    _add_goals(ministries["mpie"], 0, 1)
    api_client.get(path)  # warm per-process caches
    small, _ = _count_queries(api_client, path)
    _add_goals(ministries["moh"], 1, 6)
    large, _ = _count_queries(api_client, path)
    assert large == small, f"{path}: {small} queries for 1 goal, {large} for 7"


@pytest.mark.django_db
def test_outcome_count_ignores_soft_deleted(api_client, admin_user, ministries):
    api_client.force_authenticate(admin_user)
    goal = StrategicGoal.objects.create(title="G", ministry=ministries["mpie"])
    Outcome.objects.create(title="kept", goal=goal, ministry=ministries["mpie"])
    gone = Outcome.objects.create(title="gone", goal=goal, ministry=ministries["mpie"])
    gone.delete()  # soft delete

    _, listed = _count_queries(api_client, "/api/strategic-goals/")
    _, chain = _count_queries(api_client, "/api/strategic-goals/results_chain/")
    _, detail = _count_queries(api_client, f"/api/strategic-goals/{goal.id}/")
    assert listed.data["results"][0]["outcome_count"] == 1
    assert chain.data[0]["outcome_count"] == 1
    assert detail.data["outcome_count"] == 1


@pytest.mark.django_db
def test_proposal_list_does_not_query_per_row(api_client, planner_user, ministries):
    call_command("seed_workflows")
    api_client.force_authenticate(planner_user)

    def create(code):
        resp = api_client.post(
            "/api/project-proposals/",
            {"code": code, "title": "Road", "ministry": ministries["mpie"].id},
            format="json",
        )
        assert resp.status_code == 201, resp.data

    create("P-0")
    api_client.get("/api/project-proposals/")  # warm per-process caches (content types)
    small, _ = _count_queries(api_client, "/api/project-proposals/")
    for i in range(1, 6):
        create(f"P-{i}")
    large, resp = _count_queries(api_client, "/api/project-proposals/")
    assert resp.data["count"] == 6
    assert large == small, f"{small} queries for 1 proposal, {large} for 6"
    # Rows still carry their workflow data after the optimisation.
    assert all(r["current_state_code"] == "draft" for r in resp.data["results"])
    assert all(
        any(t["code"] == "submit" for t in r["available_transitions"])
        for r in resp.data["results"]
    )


@pytest.mark.django_db
def test_role_cache_follows_role_changes(planner_user):
    assert planner_user.role_codes == {"sector_planner"}
    assert planner_user.has_national_scope is False

    planner_user.roles.add(Role.objects.get(code="mpie_planner"))
    assert planner_user.role_codes == {"sector_planner", "mpie_planner"}
    assert planner_user.has_national_scope is True

    planner_user.roles.clear()
    assert planner_user.role_codes == frozenset()
    assert planner_user.has_national_scope is False
