"""Open data: published indicators only, checked periods only, no login."""

import pytest

from apps.datacollection.models import IndicatorValue, ReportingPeriod
from apps.indicators.models import Indicator

pytestmark = pytest.mark.django_db


@pytest.fixture
def published(ministries):
    ind = Indicator.objects.create(
        code="PUB", name="Published", unit="%", ministry=ministries["mpie"], is_public=True
    )
    Indicator.objects.create(
        code="DRAFT-PUB",
        name="Draft",
        unit="%",
        ministry=ministries["mpie"],
        is_public=True,
        status="draft",
    )
    hidden = Indicator.objects.create(
        code="HIDDEN", name="Internal", unit="%", ministry=ministries["mpie"]
    )
    ReportingPeriod.objects.create(year=2025, quarter=None, due_date="2026-01-31", is_locked=True)
    ReportingPeriod.objects.create(year=2026, quarter=1, due_date="2026-04-30", is_locked=False)
    for target in (ind, hidden):
        IndicatorValue.objects.create(indicator=target, period_year=2025, value=10)
        IndicatorValue.objects.create(
            indicator=target, period_year=2026, period_quarter=1, value=99
        )
    IndicatorValue.objects.create(
        indicator=ind, period_year=2024, value=8
    )  # not a controlled period
    IndicatorValue.objects.create(
        indicator=ind, period_year=2025, value=4, dimension="sex", category="female"
    )
    return ind


def test_catalogue_without_login(api_client, published):
    resp = api_client.get("/api/open-data/")
    assert resp.status_code == 200
    assert [i["code"] for i in resp.data["indicators"]] == ["PUB"]
    links = resp.data["datasets"][1]["downloads"]
    assert links["csv"].endswith("/api/open-data/values/?fmt=csv")


def test_indicators_dataset(api_client, published):
    rows = api_client.get("/api/open-data/indicators/").json()["rows"]
    assert [r["code"] for r in rows] == ["PUB"]
    assert "created_by" not in rows[0]
    csv_text = api_client.get("/api/open-data/indicators/", {"fmt": "csv"}).content.decode()
    assert "PUB" in csv_text and "HIDDEN" not in csv_text


def test_values_hold_back_open_periods(api_client, published):
    rows = api_client.get("/api/open-data/values/").json()["rows"]
    assert {(r["indicator_code"], r["year"], r["quarter"], r["category"]) for r in rows} == {
        ("PUB", 2024, None, ""),
        ("PUB", 2025, None, ""),
        ("PUB", 2025, None, "female"),
    }
    female = next(r for r in rows if r["category"] == "female")
    assert female["category_label"] == "Female"
    assert set(rows[0]) == {
        "indicator_code",
        "year",
        "quarter",
        "dimension",
        "category",
        "category_label",
        "value",
    }
    ReportingPeriod.objects.filter(year=2026).update(is_locked=True)
    assert len(api_client.get("/api/open-data/values/").json()["rows"]) == 4


def test_values_of_one_indicator_and_bad_format(api_client, published):
    assert api_client.get("/api/open-data/values/", {"indicator": "HIDDEN"}).json()["rows"] == []
    assert len(api_client.get("/api/open-data/values/", {"indicator": "PUB"}).json()["rows"]) == 3
    assert api_client.get("/api/open-data/values/", {"fmt": "xlsx"}).status_code == 400


def test_only_national_staff_publish(api_client, admin_user, me_user, ministries):
    ind = Indicator.objects.create(code="ME", name="M&E", unit="%", ministry=ministries["mpie"])
    url = f"/api/indicators/{ind.pk}/"
    api_client.force_authenticate(me_user)
    refused = api_client.patch(url, {"is_public": True}, format="json")
    assert refused.status_code == 400 and "is_public" in refused.data
    # Saving the form unchanged is fine.
    assert (
        api_client.patch(url, {"name": "M&E 2", "is_public": False}, format="json").status_code
        == 200
    )
    api_client.force_authenticate(admin_user)
    assert api_client.patch(url, {"is_public": True}, format="json").data["is_public"] is True
    ind.refresh_from_db()
    assert ind.is_public and ind.version == 2  # the rename, not the publishing
