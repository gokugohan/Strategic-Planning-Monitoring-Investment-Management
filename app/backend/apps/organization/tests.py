import pytest


@pytest.mark.django_db
def test_any_user_can_read_ministries(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    assert api_client.get("/api/ministries/").status_code == 200


@pytest.mark.django_db
def test_public_ministries_endpoint_is_read_only(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    # Writes go through the admin portal (/api/portal/), not the public endpoint.
    resp = api_client.post("/api/ministries/", {"code": "x", "name": "X"}, format="json")
    assert resp.status_code == 405
