"""Yearly targets (SRS IND-003): progress is judged by the target of its year."""

import pytest

from apps.common.models import AuditLog
from apps.datacollection.models import IndicatorValue

from .models import Indicator, IndicatorTarget
from .progress import achievement, target_for

pytestmark = pytest.mark.django_db
URL = "/api/indicator-targets/"


@pytest.fixture
def indicator(ministries):
    return Indicator.objects.create(
        code="LIT", name="Literacy", unit="%", ministry=ministries["mpie"], is_public=True,
        baseline_value=50, baseline_year=2020, target_value=100, target_year=2030,
        valid_min=0, valid_max=100,
    )


def add(indicator, **years):
    for year, value in years.items():
        IndicatorTarget.objects.create(
            indicator=indicator, year=int(year[1:]), value=value, source="MTP"
        )


def record(indicator, year, value):
    return IndicatorValue.objects.create(
        indicator=indicator, period_year=year, value=value, status="approved"
    )


def test_without_yearly_targets_nothing_changes(indicator):
    assert target_for(indicator, 2025) == (100, 2030)
    assert achievement(indicator, record(indicator, 2025, 60)) == 20.0


@pytest.mark.parametrize(
    ("year", "expected"),
    [(2024, (60, 2025)), (2025, (60, 2025)), (2026, (80, 2028)), (2029, (100, 2030)),
     (2031, (100, 2030)), (None, (100, 2030))],
)
def test_the_target_of_a_year(indicator, year, expected):
    add(indicator, y2025=60, y2028=80)
    assert target_for(indicator, year) == expected


def test_yearly_targets_without_a_final_one(indicator):
    indicator.target_value = indicator.target_year = None
    add(indicator, y2025=60)
    assert target_for(indicator, 2025) == (60, 2025)
    assert target_for(indicator, 2027) == (None, None)


def test_the_right_year_everywhere(indicator, api_client, admin_user):
    add(indicator, y2025=60, y2028=80)
    record(indicator, 2025, 58)
    api_client.force_authenticate(admin_user)
    [row] = api_client.get("/api/me-progress/").data
    assert (float(row["target_value"]), row["target_year"], row["progress_pct"]) == (60, 2025, 80.0)
    report = api_client.get("/api/reports/indicators-progress/export/?fmt=json").json()["rows"][0]
    assert report["target_year"] == 2025 and report["progress_pct"] == 80.0
    public = api_client.get("/api/open-data/dashboard/").data["indicators"][0]
    assert (public["target"], public["final_target"], public["achievement"]) == (60, 100, 80.0)
    assert public["yearly_targets"] == "2025: 60; 2028: 80"
    [target, _] = api_client.get(f"{URL}?indicator={indicator.pk}").data["results"]
    assert (float(target["actual"]), target["achievement"]) == (58, 80.0)
    sheet = api_client.get(f"/api/reports/indicator-sheets/?indicator={indicator.pk}")
    assert sheet.status_code == 200


def test_entering_a_target(indicator, api_client, me_user, admin_user):
    api_client.force_authenticate(me_user)
    body = {"indicator": indicator.pk, "year": 2025, "value": 60, "source": "Annual plan 2025"}
    created = api_client.post(URL, body, format="json")
    assert created.status_code == 201
    indicator.refresh_from_db()
    assert indicator.version == 2
    assert AuditLog.objects.filter(entity="indicators.IndicatorTarget", action="create").exists()
    assert api_client.post(URL, body, format="json").status_code == 400  # same year
    for wrong in (
        {"year": 2020}, {"year": 2030}, {"value": 101}, {"source": ""}, {"year": 25},
    ):
        response = api_client.post(URL, {**body, "year": 2026, **wrong}, format="json")
        assert response.status_code == 400, wrong
    one = f"{URL}{created.data['id']}/"
    assert api_client.patch(one, {"value": 61}, format="json").status_code == 200
    assert api_client.delete(one).status_code == 403  # as for the indicator itself
    api_client.force_authenticate(admin_user)
    assert api_client.delete(one).status_code == 204
    indicator.refresh_from_db()
    assert indicator.version == 4


def test_who_may_not(indicator, api_client, data_user, planner_user, ministries):
    body = {"indicator": indicator.pk, "year": 2025, "value": 60, "source": "x"}
    api_client.force_authenticate(data_user)
    assert api_client.post(URL, body, format="json").status_code == 403
    # Another ministry neither sees nor sets it.
    from apps.accounts.models import User
    from apps.rbac.models import Role

    other = User.objects.create_user(
        email="moh-me@test.tl", password="pass12345", ministry=ministries["moh"]
    )
    other.roles.add(Role.objects.get(code="me_officer"))
    add(indicator, y2026=65)
    api_client.force_authenticate(other)
    assert api_client.get(URL).data["results"] == []
    assert api_client.post(URL, body, format="json").status_code == 403
