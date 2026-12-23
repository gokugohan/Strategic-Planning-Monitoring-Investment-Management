import pytest

from apps.accounts.models import User
from apps.rbac.models import Role


@pytest.mark.django_db
def test_non_admin_blocked_from_portal(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    assert api_client.get("/api/portal/users/").status_code == 403
    assert api_client.get("/api/portal/ministries/").status_code == 403
    assert api_client.get("/api/portal/roles/").status_code == 403


@pytest.mark.django_db
def test_portal_requires_auth(api_client):
    assert api_client.get("/api/portal/users/").status_code == 401


@pytest.mark.django_db
def test_admin_can_create_user_with_role(api_client, admin_user, ministries):
    role = Role.objects.get(code="reviewer")
    api_client.force_authenticate(admin_user)
    resp = api_client.post(
        "/api/portal/users/",
        {
            "email": "new@spimis.tl",
            "full_name": "New User",
            "ministry": ministries["mpie"].id,
            "roles": [role.id],
            "password": "Secret#2026",
            "is_active": True,
        },
        format="json",
    )
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email="new@spimis.tl")
    assert user.check_password("Secret#2026")
    assert "reviewer" in user.role_codes


@pytest.mark.django_db
def test_admin_can_update_user_roles(api_client, admin_user, planner_user):
    approver = Role.objects.get(code="approver")
    api_client.force_authenticate(admin_user)
    resp = api_client.patch(
        f"/api/portal/users/{planner_user.id}/",
        {"roles": [approver.id]},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    planner_user.refresh_from_db()
    assert set(planner_user.role_codes) == {"approver"}


@pytest.mark.django_db
def test_admin_lists_users(api_client, admin_user, planner_user):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/portal/users/")
    assert resp.status_code == 200
    emails = {u["email"] for u in resp.data["results"]}
    assert {"admin@test.tl", "planner@test.tl"} <= emails


@pytest.mark.django_db
def test_admin_roles_list(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/portal/roles/")
    assert resp.status_code == 200
    assert resp.data["count"] == 11


@pytest.mark.django_db
def test_admin_can_create_reference_data(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    assert (
        api_client.post(
            "/api/portal/ministries/", {"code": "newmin", "name": "New Ministry"}, format="json"
        ).status_code
        == 201
    )
    assert (
        api_client.post(
            "/api/portal/funding-sources/",
            {"code": "eu", "name": "European Union", "source_type": "donor"},
            format="json",
        ).status_code
        == 201
    )


@pytest.mark.django_db
@pytest.mark.parametrize("change,ends", [
    ({"password": "Another-pass-26"}, True), ({"is_active": False}, True), ({"full_name": "New"}, False),
])
def test_password_reset_by_admin_ends_open_sessions(api_client, admin_user, planner_user, change, ends):
    from rest_framework.test import APIClient

    device = APIClient()
    login = device.post("/api/auth/login/", {"email": planner_user.email, "password": "pass12345"})
    assert login.status_code == 200
    api_client.force_authenticate(admin_user)
    resp = api_client.patch(f"/api/portal/users/{planner_user.pk}/", change, format="json")
    assert resp.status_code == 200
    assert device.post("/api/auth/refresh/").status_code == (401 if ends else 200)
