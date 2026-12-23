"""Change history and versioning of indicators and recorded values (§8.4, §14)."""

import pytest
from django.db import IntegrityError, transaction

from apps.common.models import AuditLog
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator


@pytest.fixture
def indicator(ministries):
    return Indicator.objects.create(
        code="IND-HIST",
        name="Births attended",
        unit="%",
        ministry=ministries["mpie"],
        baseline_value=40,
        target_value=80,
        frequency="quarterly",
    )


def _record(client, indicator, value="50", year=2025, quarter=1):
    resp = client.post(
        "/api/indicator-values/",
        {"indicator": indicator.id, "period_year": year, "period_quarter": quarter, "value": value},
        format="json",
    )
    assert resp.status_code == 201, resp.data
    return resp.data["id"]


@pytest.mark.django_db
def test_editing_a_value_requires_a_reason_and_is_recorded(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    vid = _record(api_client, indicator)

    resp = api_client.patch(f"/api/indicator-values/{vid}/", {"value": "55"}, format="json")
    assert resp.status_code == 400
    assert "reason" in resp.data

    resp = api_client.patch(
        f"/api/indicator-values/{vid}/",
        {"value": "55", "reason": "Corrected after district re-count"},
        format="json",
    )
    assert resp.status_code == 200, resp.data

    history = api_client.get(f"/api/indicator-values/{vid}/history/").data
    assert [h["action"] for h in history] == ["update", "create"]
    latest = history[0]
    assert latest["reason"] == "Corrected after district re-count"
    assert latest["changes"]["value"] == {"from": "50.0000", "to": "55.0000"}
    assert latest["actor_name"] == data_user.email
    assert "ip_address" not in latest  # ordinary users do not see request metadata


@pytest.mark.django_db
def test_recorded_value_cannot_move_to_another_period(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    vid = _record(api_client, indicator)
    resp = api_client.patch(
        f"/api/indicator-values/{vid}/",
        {"period_quarter": 2, "reason": "wrong quarter"},
        format="json",
    )
    assert resp.status_code == 400
    assert "period_quarter" in resp.data
    assert IndicatorValue.objects.get(pk=vid).period_quarter == 1


@pytest.mark.django_db
def test_delete_requires_reason_and_period_can_be_re_entered(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    vid = _record(api_client, indicator)

    assert api_client.delete(f"/api/indicator-values/{vid}/").status_code == 400
    resp = api_client.delete(f"/api/indicator-values/{vid}/?reason=Entered+twice")
    assert resp.status_code == 204

    entry = AuditLog.objects.filter(
        entity="datacollection.IndicatorValue", entity_id=str(vid), action="delete"
    ).get()
    assert entry.reason == "Entered twice"
    assert entry.actor == data_user

    # The deleted row is kept for history but no longer blocks the period.
    new_id = _record(api_client, indicator, value="51")
    assert new_id != vid
    assert IndicatorValue.all_objects.filter(pk=vid, is_deleted=True).exists()


@pytest.mark.django_db
def test_database_rejects_duplicate_annual_values(indicator):
    IndicatorValue.objects.create(indicator=indicator, period_year=2024, value=1)
    with pytest.raises(IntegrityError), transaction.atomic():
        IndicatorValue.objects.create(indicator=indicator, period_year=2024, value=2)


@pytest.mark.django_db
def test_indicator_version_increments_only_on_definition_changes(api_client, me_user, indicator):
    api_client.force_authenticate(me_user)
    url = f"/api/indicators/{indicator.id}/"

    resp = api_client.patch(url, {"description": "Clarified wording"}, format="json")
    assert resp.status_code == 200, resp.data
    assert resp.data["version"] == 1

    resp = api_client.patch(
        url, {"target_value": "85", "reason": "MTP mid-term review"}, format="json"
    )
    assert resp.data["version"] == 2

    resp = api_client.patch(url, {"target_value": "85"}, format="json")  # unchanged
    assert resp.data["version"] == 2

    history = api_client.get(f"{url}history/").data
    target_change = next(h for h in history if "target_value" in h["changes"])
    assert target_change["reason"] == "MTP mid-term review"
    assert target_change["changes"]["version"] == {"from": "1", "to": "2"}


@pytest.mark.django_db
def test_history_is_visible_only_to_those_who_can_read_the_record(
    api_client, data_user, indicator, ministries
):
    from apps.accounts.models import User
    from apps.rbac.models import Role

    api_client.force_authenticate(data_user)
    vid = _record(api_client, indicator)

    other = User.objects.create_user(
        email="moh@test.tl", password="pass12345", ministry=ministries["moh"]
    )
    other.roles.add(Role.objects.get(code="sector_planner"))
    api_client.force_authenticate(other)
    assert api_client.get(f"/api/indicator-values/{vid}/history/").status_code == 404
    assert api_client.get(f"/api/indicators/{indicator.id}/history/").status_code == 404


@pytest.mark.django_db
def test_audit_log_lists_actor_names(api_client, admin_user, data_user, indicator):
    api_client.force_authenticate(data_user)
    _record(api_client, indicator)
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/audit-logs/?page_size=50")
    assert resp.status_code == 200
    entries = resp.data["results"] if isinstance(resp.data, dict) else resp.data
    assert any(e["actor_name"] == data_user.email for e in entries)


# ---------------------------------------------------------------------------
# Validation of recorded values: frequency consistency and range (§8.5)
# ---------------------------------------------------------------------------
@pytest.fixture
def annual_pct(ministries):
    return Indicator.objects.create(
        code="IND-ANNUAL-PCT",
        name="Literacy rate",
        unit="%",
        ministry=ministries["mpie"],
        frequency="annual",
        valid_min=0,
        valid_max=100,
    )


def _post(client, indicator, **fields):
    return client.post(
        "/api/indicator-values/",
        {"indicator": indicator.id, "period_year": 2025, **fields},
        format="json",
    )


@pytest.mark.django_db
def test_annual_indicator_rejects_quarterly_values(api_client, data_user, annual_pct):
    api_client.force_authenticate(data_user)
    resp = _post(api_client, annual_pct, period_quarter=2, value="50")
    assert resp.status_code == 400
    assert "annually" in str(resp.data["period_quarter"])
    assert _post(api_client, annual_pct, value="50").status_code == 201


@pytest.mark.django_db
def test_legacy_quarterly_row_on_annual_indicator_can_still_be_corrected(
    api_client, data_user, annual_pct
):
    legacy = IndicatorValue.objects.create(
        indicator=annual_pct, period_year=2025, period_quarter=4, value=40
    )
    api_client.force_authenticate(data_user)
    resp = api_client.patch(
        f"/api/indicator-values/{legacy.id}/",
        {"value": "41", "reason": "typo"},
        format="json",
    )
    assert resp.status_code == 200, resp.data


@pytest.mark.django_db
@pytest.mark.parametrize(
    "value,ok", [("0", True), ("100", True), ("100.01", False), ("-1", False), ("140000", False)]
)
def test_values_outside_the_valid_range_are_rejected(api_client, data_user, annual_pct, value, ok):
    api_client.force_authenticate(data_user)
    resp = _post(api_client, annual_pct, value=value)
    assert (resp.status_code == 201) is ok, resp.data
    if not ok:
        assert resp.data["value"] == ["Must be between 0 and 100 % for this indicator."]


@pytest.mark.django_db
def test_range_applies_to_corrections_and_to_bulk_sync(api_client, data_user, annual_pct):
    api_client.force_authenticate(data_user)
    vid = _post(api_client, annual_pct, value="50").data["id"]
    resp = api_client.patch(
        f"/api/indicator-values/{vid}/", {"value": "500", "reason": "x"}, format="json"
    )
    assert resp.status_code == 400

    resp = api_client.post(
        "/api/data-collection/sync/",
        {"records": [{"indicator": annual_pct.id, "period_year": 2024, "value": "250"}]},
        format="json",
    )
    assert resp.data["counts"] == {"created": 0, "duplicate": 0, "error": 1}


@pytest.mark.django_db
def test_indicator_range_must_be_consistent(api_client, me_user, annual_pct):
    api_client.force_authenticate(me_user)
    url = f"/api/indicators/{annual_pct.id}/"
    resp = api_client.patch(url, {"valid_min": "60", "valid_max": "50"}, format="json")
    assert resp.status_code == 400 and "valid_max" in resp.data
    resp = api_client.patch(url, {"target_value": "120"}, format="json")
    assert resp.status_code == 400 and "target_value" in resp.data
    resp = api_client.patch(url, {"valid_max": "90"}, format="json")
    assert resp.status_code == 200 and resp.data["version"] == 2  # range is part of the definition


@pytest.mark.django_db
def test_progress_ignores_quarterly_rows_on_annual_indicators(api_client, data_user, annual_pct):
    IndicatorValue.objects.create(indicator=annual_pct, period_year=2025, value=60)
    IndicatorValue.objects.create(indicator=annual_pct, period_year=2025, period_quarter=4, value=99)
    api_client.force_authenticate(data_user)
    row = next(r for r in api_client.get("/api/me-progress/").data if r["id"] == annual_pct.id)
    assert row["latest_value"] == "60.0000"
    assert row["latest_period"] == "2025"
