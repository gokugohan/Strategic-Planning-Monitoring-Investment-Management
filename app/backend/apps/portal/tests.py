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
            "password": "Secret-Dili#2026",
            "is_active": True,
        },
        format="json",
    )
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email="new@spimis.tl")
    assert user.check_password("Secret-Dili#2026")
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


def _sign_in(client, email, password):
    client.force_authenticate(None)
    body = {"email": email, "password": password}
    return client.post("/api/auth/login/", body, format="json")


@pytest.mark.django_db
def test_password_set_by_an_admin_must_be_replaced(api_client, admin_user, planner_user):
    api_client.force_authenticate(admin_user)
    url = f"/api/portal/users/{planner_user.pk}/"
    chosen = "Chosen-by-admin-1"
    assert api_client.patch(url, {"password": chosen}, format="json").status_code == 200

    assert _sign_in(api_client, planner_user.email, chosen).data["user"]["must_change_password"]
    refused = api_client.get("/api/indicators/")
    assert refused.status_code == 403
    assert refused.data["detail"].code == "password_change_required"

    change = "/api/auth/password/change/"
    origin = {"HTTP_ORIGIN": "http://testserver"}
    same = {"old_password": chosen, "new_password": chosen}
    assert api_client.post(change, same, format="json", **origin).status_code == 400
    own = {"old_password": chosen, "new_password": "Only-I-know-this-2"}
    assert api_client.post(change, own, format="json", **origin).status_code == 200
    assert api_client.get("/api/indicators/").status_code == 200


@pytest.mark.django_db
def test_short_passwords_are_refused(api_client, admin_user, planner_user):
    api_client.force_authenticate(admin_user)
    url = f"/api/portal/users/{planner_user.pk}/"
    assert api_client.patch(url, {"password": "Kafe-Dili-1"}, format="json").status_code == 400


@pytest.mark.django_db
def test_only_a_superuser_manages_superusers(api_client, admin_user, planner_user, seeded_roles):
    manager = User.objects.create_user(email="manager@test.tl", password="pass12345")
    manager.roles.add(Role.objects.get(code="system_admin"))
    api_client.force_authenticate(manager)

    def patch(user, **data):
        return api_client.patch(f"/api/portal/users/{user.pk}/", data, format="json")

    assert patch(manager, is_superuser=True).status_code == 403
    assert patch(planner_user, is_superuser=True).status_code == 403
    assert patch(admin_user, password="Taking-over-1234").status_code == 403
    assert patch(planner_user, full_name="Changed", is_superuser=False).status_code == 200


@pytest.mark.django_db
def test_admins_cannot_lock_themselves_out(api_client, admin_user, seeded_roles):
    manager = User.objects.create_user(email="manager@test.tl", password="pass12345")
    manager.roles.add(Role.objects.get(code="system_admin"))
    api_client.force_authenticate(manager)
    url = f"/api/portal/users/{manager.pk}/"
    assert api_client.patch(url, {"is_active": False}, format="json").status_code == 400
    assert api_client.patch(url, {"roles": []}, format="json").status_code == 400


@pytest.mark.django_db
def test_mfa_reset_of_a_superuser_needs_a_superuser(api_client, admin_user, seeded_roles):
    manager = User.objects.create_user(email="manager@test.tl", password="pass12345")
    manager.roles.add(Role.objects.get(code="system_admin"))
    api_client.force_authenticate(manager)
    assert api_client.post(f"/api/portal/users/{admin_user.pk}/mfa-reset/").status_code == 403


@pytest.mark.django_db
def test_logo_is_served_to_everyone_and_checked(api_client, admin_user):
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (2, 2)).save(buffer, "PNG")
    api_client.force_authenticate(admin_user)

    def put(name, content):
        body = {"logo": SimpleUploadedFile(name, content)}
        return api_client.put("/api/portal/settings/", body, format="multipart")

    assert api_client.get("/api/portal/settings/public/logo/").status_code == 404
    assert put("logo.gif", b"GIF89a").status_code == 400
    assert put("logo.png", buffer.getvalue()).status_code == 200
    api_client.force_authenticate(None)
    url = api_client.get("/api/portal/settings/public/").data["logo"]
    image = api_client.get(url)
    assert image.status_code == 200
    assert b"".join(image.streaming_content) == buffer.getvalue()
