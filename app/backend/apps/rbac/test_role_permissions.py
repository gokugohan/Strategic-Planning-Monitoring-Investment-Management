"""The Roles & permissions page: changes to the matrix made by administrators."""

import pytest

from apps.common.models import AuditLog
from apps.planning.models import StrategicGoal
from apps.rbac.matrix import WRITE_RULES, rules_in_force
from apps.rbac.models import Role, RolePermission

URL = "/api/portal/role-permissions/"
pytestmark = pytest.mark.django_db


def put(client, role, rules, reason="Decision 12/2026"):
    return client.put(f"{URL}{role}/", {"rules": rules, "reason": reason}, format="json")


def rule(actions, scope="ministry", own_only=False):
    return {"actions": actions, "scope": scope, "own_only": own_only}


@pytest.fixture
def admin(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    return api_client


@pytest.fixture
def as_user():
    """Requests as a user, loaded afresh each time as in real requests."""
    from rest_framework.test import APIClient

    def client(user):
        c = APIClient()
        c.force_authenticate(type(user).objects.get(pk=user.pk))
        return c

    return client


@pytest.fixture
def goal(planner_user):
    return StrategicGoal.objects.create(title="G", ministry=planner_user.ministry)


def test_page_shows_the_defaults(admin):
    data = admin.get(URL).data
    assert len(data["roles"]) == 11
    roles = {r["code"]: r for r in data["roles"]}
    assert {c for c, r in roles.items() if r["locked"]} == {
        "system_admin", "auditor", "donor_viewer", "public_user",
    }
    for code, r in roles.items():
        for resource, shown in r["rules"].items():
            default = WRITE_RULES[resource].get(code)
            assert shown["actions"] == (default.actions if default else "")
            assert shown["actions"] == shown["default"]["actions"]


def test_change_applies_at_once_and_can_be_reset(admin, as_user, planner_user, goal):
    url = f"/api/strategic-goals/{goal.pk}/"
    assert as_user(planner_user).patch(url, {"title": "A"}, format="json").status_code == 200

    resp = put(admin, "sector_planner", {"planning": rule("")})
    assert resp.status_code == 200 and resp.data["rules"]["planning"]["actions"] == ""
    assert as_user(planner_user).patch(url, {"title": "B"}, format="json").status_code == 403
    assert as_user(planner_user).get(url).status_code == 200  # reading is unchanged
    me = as_user(planner_user).get("/api/auth/me/").data["permissions"]
    assert me["planning"]["edit"] is None and me["program"]["edit"] == "ministry"

    put(admin, "sector_planner", {"planning": rule("DEC")})
    assert as_user(planner_user).delete(f"{url}?reason=x").status_code == 204

    # Back to the default leaves nothing stored.
    assert put(admin, "sector_planner", {"planning": rule("CE")}).status_code == 200
    assert not RolePermission.objects.exists()


def test_new_grant_stays_inside_the_ministry(admin, as_user, finance_user, ministries, goal):
    put(admin, "financial_officer", {"planning": rule("E")})
    other = StrategicGoal.objects.create(title="H", ministry=ministries["moh"])
    client = as_user(finance_user)
    assert client.patch(f"/api/strategic-goals/{goal.pk}/", {"title": "X"}, format="json").status_code == 200
    assert client.patch(f"/api/strategic-goals/{other.pk}/", {"title": "X"}, format="json").status_code == 404
    assert client.post("/api/strategic-goals/", {"title": "N"}, format="json").status_code == 403


def test_every_save_is_audited_with_its_reason(admin, admin_user):
    put(admin, "me_officer", {"indicator": rule("CED"), "document": rule("CED")})
    entry = AuditLog.objects.get(entity="rbac.Role", changes__has_key="indicator")
    assert entry.changes == {
        "indicator": {"from": "create, edit (own ministry)", "to": "create, edit, delete (own ministry)"}
    }
    assert entry.reason == "Decision 12/2026"
    # Saving the same again changes and records nothing.
    count = AuditLog.objects.count()
    put(admin, "me_officer", {"indicator": rule("CED")})
    assert AuditLog.objects.count() == count
    assert put(admin, "me_officer", {"indicator": rule("C")}, reason="").status_code == 400


@pytest.mark.parametrize("role,rules", [
    ("system_admin", {"planning": rule("")}),                      # cannot lock everyone out
    ("auditor", {"planning": rule("E", "national")}),              # oversight stays read-only
    ("donor_viewer", {"proposal": rule("C")}),
    ("public_user", {"planning": rule("C")}),
    ("approver", {"proposal": rule("C", "national")}),             # maker-checker
    ("reviewer", {"indicator_value": rule("E")}),
    ("sector_planner", {"planning": rule("E", "national")}),       # cannot even read other ministries
    ("sector_planner", {"budget_config": rule("E", "national")}),
    ("mpie_planner", {"budget_config": rule("E", "ministry")}),
    ("sector_planner", {"planning": rule("CE", own_only=True)}),   # not enforced there
    ("sector_planner", {"planning": rule("CX")}),
    ("sector_planner", {"nonsense": rule("C")}),
    ("sector_planner", {}),
])
def test_unsafe_or_invalid_changes_are_refused(admin, role, rules):
    assert put(admin, role, rules).status_code == 400
    assert not RolePermission.objects.exists()


def test_one_bad_rule_saves_nothing(admin):
    resp = put(admin, "sector_planner", {"planning": rule(""), "budget_config": rule("E", "national")})
    assert resp.status_code == 400 and not RolePermission.objects.exists()


def test_locked_roles_ignore_stored_rows(as_user, admin_user, ministries):
    user = type(admin_user).objects.create_user(email="sa@test.tl", password="x", ministry=ministries["mpie"])
    role = Role.objects.get(code="system_admin")
    user.roles.add(role)
    RolePermission.objects.create(role=role, resource="planning", actions="", scope="national")
    assert as_user(user).post("/api/strategic-goals/", {"title": "N"}, format="json").status_code == 201


def test_only_system_admins(as_user, planner_user, ministries):
    national = type(planner_user).objects.create_user(email="n@test.tl", password="x")
    national.roles.add(Role.objects.get(code="mpie_planner"))
    for user in (planner_user, national):
        assert as_user(user).get(URL).status_code == 403
        assert put(as_user(user), "sector_planner", {"planning": rule("CED")}).status_code == 403


def test_rules_in_force_follow_changes(admin):
    put(admin, "data_provider", {"indicator_value": rule("")})
    put(admin, "financial_officer", {"indicator_value": rule("C")})
    roles = set(rules_in_force("indicator_value"))
    assert "data_provider" not in roles and "financial_officer" in roles


def test_goal_page_tells_planners_what_they_may_do(as_user, planner_user, goal):
    data = as_user(planner_user).get(f"/api/strategic-goals/{goal.pk}/overview/").data
    assert data["can_edit"] is True and data["can_monitor"] is True
