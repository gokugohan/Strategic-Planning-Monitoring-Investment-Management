import pytest


@pytest.mark.django_db
def test_login_returns_token_and_profile(api_client, admin_user):
    resp = api_client.post(
        "/api/auth/login/",
        {"email": "admin@test.tl", "password": "pass12345"},
        format="json",
    )
    assert resp.status_code == 200
    assert "access" in resp.data and "refresh" in resp.data
    assert resp.data["user"]["email"] == "admin@test.tl"
    assert "system_admin" in resp.data["user"]["role_codes"]
    assert resp.data["user"]["has_national_scope"] is True


@pytest.mark.django_db
def test_login_rejects_bad_credentials(api_client, admin_user):
    resp = api_client.post(
        "/api/auth/login/",
        {"email": "admin@test.tl", "password": "wrong"},
        format="json",
    )
    assert resp.status_code == 401


@pytest.mark.django_db
def test_me_requires_authentication(api_client):
    assert api_client.get("/api/auth/me/").status_code == 401


@pytest.mark.django_db
def test_me_returns_current_user(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/auth/me/")
    assert resp.status_code == 200
    assert resp.data["email"] == "planner@test.tl"
    assert resp.data["has_national_scope"] is False
