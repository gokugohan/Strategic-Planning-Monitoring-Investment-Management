import pytest

from apps.indicators.models import Indicator


def _payload(ministry_id, **overrides):
    data = {
        "code": "IND-TEST",
        "name": "Test indicator",
        "unit": "%",
        "direction": "increase",
        "frequency": "annual",
        "ministry": ministry_id,
        "disaggregations": ["sex", "municipality"],
    }
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_create_indicator_sets_created_by(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = api_client.post("/api/indicators/", _payload(ministries["mpie"].id), format="json")
    assert resp.status_code == 201, resp.data
    ind = Indicator.objects.get(id=resp.data["id"])
    assert ind.created_by == planner_user
    assert ind.version == 1


@pytest.mark.django_db
def test_invalid_disaggregation_rejected(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = api_client.post(
        "/api/indicators/",
        _payload(ministries["mpie"].id, code="IND-BAD", disaggregations=["sex", "nonsense"]),
        format="json",
    )
    assert resp.status_code == 400
    assert "disaggregations" in resp.data


@pytest.mark.django_db
def test_ministry_scoped_user_sees_only_own_indicators(api_client, planner_user, ministries):
    Indicator.objects.create(code="IND-MPIE", name="A", unit="%", ministry=ministries["mpie"])
    Indicator.objects.create(code="IND-MOH", name="B", unit="%", ministry=ministries["moh"])
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/indicators/")
    assert resp.status_code == 200
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["code"] == "IND-MPIE"


@pytest.mark.django_db
def test_disaggregation_dimensions_endpoint(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/disaggregation-dimensions/")
    assert resp.status_code == 200
    codes = {d["code"] for d in resp.data}
    assert {"sex", "age", "municipality", "disability", "sector", "institution"} == codes
