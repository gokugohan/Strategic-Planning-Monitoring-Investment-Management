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
