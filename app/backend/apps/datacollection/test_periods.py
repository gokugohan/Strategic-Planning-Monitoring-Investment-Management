"""Reporting periods: lock, edit grants, completeness and timeliness."""

from datetime import timedelta

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import User
from apps.common.models import AuditLog
from apps.datacollection.models import EditGrant, IndicatorValue, ReportingPeriod
from apps.datacollection.periods import period_status
from apps.indicators.models import Indicator
from apps.notifications.models import Notification
from apps.rbac.models import Role

pytestmark = pytest.mark.django_db
URL = "/api/reporting-periods/"


def days(n):
    return timezone.localdate() + timedelta(days=n)


def _indicator(ministry, code, frequency="quarterly", **kw):
    return Indicator.objects.create(
        code=code, name=code, unit="%", ministry=ministry, frequency=frequency, **kw
    )


def _value(indicator, quarter=4, **kw):
    return IndicatorValue.objects.create(
        indicator=indicator, period_year=2026, period_quarter=quarter, value=1, **kw
    )


@pytest.fixture
def indicator(ministries):
    return _indicator(ministries["mpie"], "OWN-1")


@pytest.fixture
def period(db):
    return ReportingPeriod.objects.create(year=2026, quarter=4, due_date=days(10))


@pytest.fixture
def locked(period):
    period.is_locked = True
    period.save()
    return period


@pytest.fixture
def moh_user(seeded_roles, ministries):
    user = User.objects.create_user(
        email="moh-data@test.tl", password="pass12345", ministry=ministries["moh"]
    )
    user.roles.add(Role.objects.get(code="data_provider"))
    return user


def _attempts(client, indicator, value):
    """Every way of changing a value of 2026 Q4; {route: was it accepted}."""
    record = {"indicator": indicator.id, "period_year": 2026, "period_quarter": 4}
    dim = {**record, "dimension": "sex"}
    url = f"/api/indicator-values/{value.id}/"
    out = {}
    r = client.post(
        "/api/indicator-values/", {**dim, "category": "a", "value": "1"}, format="json"
    )
    out["create"] = r.status_code == 201
    r = client.post(
        "/api/data-collection/sync/",
        {"records": [{**dim, "category": "b", "value": "1"}]},
        format="json",
    )
    out["sync"] = r.data["counts"]["created"] == 1
    csv = f"indicator_code,period_year,period_quarter,dimension,category,value\n{indicator.code},2026,4,sex,c,1\n"
    r = client.post(
        "/api/data-collection/import/",
        {"file": SimpleUploadedFile("v.csv", csv.encode(), content_type="text/csv")},
        format="multipart",
    )
    out["import"] = r.data["counts"]["created"] == 1
    r = client.patch(url, {"value": "2", "reason": "typo"}, format="json")
    out["edit"] = r.status_code == 200
    out["delete"] = client.delete(f"{url}?reason=typo").status_code == 204
    return out


@pytest.fixture
def sex_indicator(ministries):
    return _indicator(ministries["mpie"], "OWN-SEX", disaggregations=["sex"])


# --- lock -----------------------------------------------------------------------
def test_open_period_accepts_every_route(api_client, data_user, sex_indicator, period):
    api_client.force_authenticate(data_user)
    assert all(_attempts(api_client, sex_indicator, _value(sex_indicator)).values())


def test_locked_period_refuses_every_route(api_client, data_user, sex_indicator, locked):
    value = _value(sex_indicator)
    api_client.force_authenticate(data_user)
    assert not any(_attempts(api_client, sex_indicator, value).values())
    value.refresh_from_db()
    assert value.value == 1 and IndicatorValue.objects.count() == 1


def test_lock_covers_only_its_own_period(api_client, data_user, indicator, locked):
    api_client.force_authenticate(data_user)
    for quarter in (3, None):  # another quarter, and the annual figure
        resp = api_client.post(
            "/api/indicator-values/",
            {
                "indicator": indicator.id,
                "period_year": 2026,
                "period_quarter": quarter,
                "value": "1",
            },
            format="json",
        )
        assert resp.status_code == 201, resp.data


def test_national_planner_can_still_correct_locked_data(
    api_client, admin_user, sex_indicator, locked
):
    api_client.force_authenticate(admin_user)
    assert all(_attempts(api_client, sex_indicator, _value(sex_indicator)).values())


# --- grants ------------------------------------------------------------------------
def _grant(client, period, ministry, until=3):
    return client.post(
        f"{URL}{period.id}/grant/",
        {"ministry": ministry.id, "reason": "Late survey", "expires_on": str(days(until))},
        format="json",
    )


def test_grant_opens_the_period_for_that_ministry_only(
    api_client, admin_user, data_user, moh_user, sex_indicator, ministries, locked
):
    api_client.force_authenticate(admin_user)
    assert _grant(api_client, locked, ministries["mpie"]).status_code == 204

    api_client.force_authenticate(data_user)
    assert all(_attempts(api_client, sex_indicator, _value(sex_indicator)).values())

    other = _indicator(ministries["moh"], "MOH-1", disaggregations=["sex"])
    api_client.force_authenticate(moh_user)
    assert not any(_attempts(api_client, other, _value(other)).values())


def test_expired_and_revoked_grants_do_not_work(
    api_client, admin_user, data_user, sex_indicator, ministries, locked
):
    value = _value(sex_indicator)
    grant = EditGrant.objects.create(
        period=locked, ministry=ministries["mpie"], reason="r", expires_on=days(-1)
    )
    api_client.force_authenticate(data_user)
    assert not any(_attempts(api_client, sex_indicator, value).values())

    grant.expires_on = days(0)  # the last day itself still counts
    grant.save()
    assert _attempts(api_client, sex_indicator, value)["edit"]

    value = _value(sex_indicator, dimension="sex", category="z")
    api_client.force_authenticate(admin_user)
    resp = api_client.post(
        f"{URL}{locked.id}/revoke/", {"ministry": ministries["mpie"].id}, format="json"
    )
    assert resp.status_code == 204
    api_client.force_authenticate(data_user)
    resp = api_client.patch(
        f"/api/indicator-values/{value.id}/", {"value": "9", "reason": "x"}, format="json"
    )
    assert resp.status_code == 403 and "2026 Q4 is locked" in str(resp.data["detail"])


def test_old_grants_stay_dead_after_relocking(
    api_client, admin_user, data_user, sex_indicator, ministries, locked
):
    api_client.force_authenticate(admin_user)
    _grant(api_client, locked, ministries["mpie"], until=30)
    assert api_client.post(f"{URL}{locked.id}/unlock/").status_code == 400  # needs a reason
    resp = api_client.post(f"{URL}{locked.id}/unlock/", {"reason": "Re-survey"}, format="json")
    assert resp.data["is_locked"] is False
    assert api_client.post(f"{URL}{locked.id}/lock/").data["is_locked"] is True

    api_client.force_authenticate(data_user)
    assert not any(_attempts(api_client, sex_indicator, _value(sex_indicator)).values())
    assert AuditLog.objects.filter(
        entity="datacollection.ReportingPeriod", reason="Re-survey", actor=admin_user
    ).exists()


def test_grant_validation(api_client, admin_user, ministries, period):
    api_client.force_authenticate(admin_user)
    assert _grant(api_client, period, ministries["mpie"]).status_code == 400  # not locked
    period.is_locked = True
    period.save()
    assert _grant(api_client, period, ministries["mpie"], until=-1).status_code == 400


# --- access requests -----------------------------------------------------------------
def test_provider_requests_access_and_admins_are_told(
    api_client, admin_user, data_user, planner_user, locked, ministries
):
    url = f"{URL}{locked.id}/request-access/"
    api_client.force_authenticate(data_user)
    assert api_client.post(url, {}, format="json").status_code == 400
    assert api_client.post(url, {"reason": "New data"}, format="json").status_code == 204
    note = Notification.objects.get(recipient=admin_user)
    assert "MPIE" in note.title and "New data" in note.message

    api_client.force_authenticate(planner_user)  # does not enter indicator values
    assert api_client.post(url, {"reason": "x"}, format="json").status_code == 403


# --- administration --------------------------------------------------------------------
def test_only_administrators_manage_periods(
    api_client, data_user, me_user, planner_user, locked, ministries
):
    body = {"ministry": ministries["mpie"].id, "reason": "r", "expires_on": str(days(5))}
    for user in (data_user, me_user, planner_user):
        api_client.force_authenticate(user)
        new = {"year": 2030, "due_date": str(days(5))}
        assert api_client.post(URL, new, format="json").status_code == 403
        for action in ("lock", "unlock", "grant", "revoke", "ministry-rule"):
            resp = api_client.post(f"{URL}{locked.id}/{action}/", body, format="json")
            assert resp.status_code == 403, (user.email, action)
        assert api_client.delete(f"{URL}{locked.id}/").status_code == 403
        assert api_client.get(URL).status_code == 200


def test_opening_a_period_invites_only_the_ministries_that_report(
    api_client, admin_user, data_user, moh_user, indicator
):
    api_client.force_authenticate(admin_user)
    body = {"year": 2027, "quarter": 1, "due_date": str(days(20))}
    assert api_client.post(URL, body, format="json").status_code == 201
    assert Notification.objects.filter(recipient=data_user, title__contains="2027 Q1").exists()
    assert not Notification.objects.filter(recipient=moh_user).exists()  # no indicators due
    assert all("moh-data@test.tl" not in m.to for m in mail.outbox)


def test_period_rules(api_client, admin_user, locked):
    api_client.force_authenticate(admin_user)
    annual = {"year": 2026, "due_date": str(days(5))}
    assert api_client.post(URL, annual, format="json").status_code == 201
    assert api_client.post(URL, annual, format="json").status_code == 400  # duplicate annual
    assert api_client.post(URL, {**annual, "quarter": 5}, format="json").status_code == 400
    url = f"{URL}{locked.id}/"
    assert api_client.patch(url, {"quarter": 1}, format="json").status_code == 400
    assert api_client.patch(url, {"due_date": str(days(9))}, format="json").status_code == 200
    assert api_client.patch(url, {"is_locked": False}, format="json").status_code == 200
    locked.refresh_from_db()
    assert locked.is_locked and locked.quarter == 4  # the lock changes only via lock/unlock
    assert api_client.delete(url).status_code == 400  # deleting would bypass the lock


# --- completeness and timeliness ---------------------------------------------------------
def test_completeness_and_timeliness(ministries, period):
    mpie = ministries["mpie"]
    on_time, late, partial, _ = (_indicator(mpie, f"I{i}") for i in range(4))
    _indicator(mpie, "ANNUAL", "annual")  # not due in a quarter
    _indicator(mpie, "RETIRED", status="retired")
    _value(on_time)
    v = _value(late)
    IndicatorValue.objects.filter(pk=v.pk).update(created_at=timezone.now() + timedelta(days=11))
    _value(partial, dimension="sex", category="female")  # a breakdown without a total

    (row,) = period_status(period)
    assert (row["expected"], row["submitted"], row["on_time"]) == (4, 2, 1)
    assert (row["completeness"], row["timeliness"]) == (50.0, 25.0)
    assert [m["code"] for m in row["missing"]] == ["I2", "I3"]


def test_semiannual_indicators_are_due_in_q2_and_q4(ministries):
    _indicator(ministries["mpie"], "HALF", "semiannual")
    counts = [
        len(period_status(ReportingPeriod.objects.create(year=2026, quarter=q, due_date=days(1))))
        for q in (1, 2, 3, 4)
    ]
    assert counts == [0, 1, 0, 1]


def test_checks_can_be_switched_per_ministry(api_client, admin_user, ministries, period):
    for code in ("mpie", "moh"):
        _indicator(ministries[code], code.upper())
    api_client.force_authenticate(admin_user)
    rule_url = f"{URL}{period.id}/ministry-rule/"
    moh = ministries["moh"].id

    def row():
        rows = api_client.get(f"{URL}{period.id}/status/").data
        return {r["ministry"]: r for r in rows}

    api_client.post(rule_url, {"ministry": moh, "timeliness": False}, format="json")
    assert row()[moh]["timeliness"] is None and row()[moh]["completeness"] == 0
    assert row()[ministries["mpie"].id]["timeliness"] == 0

    # Extending the date must not reset the switch set before.
    api_client.post(rule_url, {"ministry": moh, "due_date": str(days(30))}, format="json")
    assert row()[moh]["due_date"] == days(30) and row()[moh]["timeliness_enabled"] is False


def test_ministry_users_see_only_their_own_status(api_client, data_user, ministries, period):
    for code in ("mpie", "moh"):
        _indicator(ministries[code], code.upper())
    api_client.force_authenticate(data_user)
    rows = api_client.get(f"{URL}{period.id}/status/").data
    assert [r["ministry"] for r in rows] == [ministries["mpie"].id]
