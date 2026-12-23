"""Indicator values count only after someone else has approved them."""

import pytest

from apps.accounts.models import User
from apps.common.models import AuditLog
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.notifications.models import Notification
from apps.portal.models import SystemSettings
from apps.rbac.models import Role

pytestmark = pytest.mark.django_db
LIST, REVIEW = "/api/indicator-values/to-review/", "/api/indicator-values/review/"


@pytest.fixture
def indicator(ministries):
    return Indicator.objects.create(
        code="ind-r", name="Coverage", unit="%", ministry=ministries["mpie"],
        baseline_value=0, target_value=100, frequency="annual", is_public=True,
    )


def person(role, ministry, email=None):
    user = User.objects.create_user(
        email=email or f"{role}@test.tl", password="x", ministry=ministry
    )
    user.roles.add(Role.objects.get(code=role))
    return user


@pytest.fixture
def reviewer(seeded_roles, ministries):
    return person("reviewer", ministries["mpie"])


@pytest.fixture
def entered(api_client, data_user, indicator):
    IndicatorValue.objects.create(indicator=indicator, period_year=2024, value=30)
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/indicator-values/",
        {"indicator": indicator.pk, "period_year": 2025, "value": "50"}, format="json",
    )
    assert resp.status_code == 201 and resp.data["status"] == "pending"
    return IndicatorValue.objects.get(pk=resp.data["id"])


def latest(client):
    return client.get("/api/me-progress/").data[0]["latest_value"]


def send(client, value, decision="approve", figure=None, **extra):
    items = [{"id": value.pk, "value": figure or str(value.value)}]
    return client.post(REVIEW, {"items": items, "decision": decision, **extra}, format="json")


def test_value_counts_only_after_approval(api_client, reviewer, entered):
    row = api_client.get("/api/me-progress/").data[0]
    assert row["latest_value"] == "30.0000" and row["in_review"] == 1
    assert send(api_client, entered).status_code == 403  # the data provider

    api_client.force_authenticate(reviewer)
    waiting = api_client.get(LIST).data["results"]
    assert [w["id"] for w in waiting] == [entered.pk]
    assert waiting[0]["previous_value"] == "30.0000" and waiting[0]["previous_year"] == 2024
    assert latest(api_client) == "30.0000"
    assert send(api_client, entered).status_code == 200
    assert latest(api_client) == "50.0000"
    assert api_client.get(LIST).data["count"] == 0
    log = AuditLog.objects.filter(
        entity="datacollection.IndicatorValue", entity_id=str(entered.pk)
    ).order_by("-id").first()
    assert log.actor == reviewer
    assert log.changes["status"] == {"from": "pending", "to": "approved"}


def test_return_needs_a_comment_and_tells_the_submitter(api_client, reviewer, data_user, entered):
    api_client.force_authenticate(reviewer)
    assert send(api_client, entered, "return").status_code == 400
    assert send(api_client, entered, "return", comment="Check the census").status_code == 200
    note = Notification.objects.get(recipient=data_user)
    assert "ind-r 2025" in note.message and "Check the census" in note.message
    assert latest(api_client) == "30.0000"

    # Correcting it sends it for review again.
    api_client.force_authenticate(data_user)
    assert api_client.get("/api/me-progress/").data[0]["returned"] == 1
    resp = api_client.patch(
        f"/api/indicator-values/{entered.pk}/", {"value": "48", "reason": "Census"}, format="json"
    )
    assert resp.data["status"] == "pending" and resp.data["review_comment"] == ""


def test_nobody_reviews_their_own_value(api_client, admin_user, entered):
    api_client.force_authenticate(admin_user)
    url = f"/api/indicator-values/{entered.pk}/"
    assert api_client.patch(url, {"value": "55", "reason": "Typo"}, format="json").status_code == 200
    entered.refresh_from_db()
    assert api_client.get(LIST).data["count"] == 0
    assert send(api_client, entered).status_code == 400


def test_a_value_corrected_meanwhile_is_not_approved_unseen(api_client, reviewer, entered):
    api_client.force_authenticate(reviewer)
    assert send(api_client, entered, figure="49").status_code == 400
    entered.refresh_from_db()
    assert entered.status == "pending"


def test_reviewer_of_another_ministry_cannot_review(api_client, seeded_roles, ministries, entered):
    api_client.force_authenticate(person("reviewer", ministries["moh"], "moh@test.tl"))
    assert api_client.get(LIST).data["count"] == 0
    assert send(api_client, entered).status_code == 400


def test_overview_and_open_data(api_client, reviewer, entered, client):
    api_client.force_authenticate(reviewer)
    actions = {a["key"]: a["count"] for a in api_client.get("/api/dashboard/summary/").data["actions"]}
    assert actions["data_review"] == 1
    from apps.reporting.open_data import published_values

    published = published_values(Indicator.objects.all())
    assert [v.period_year for v in published] == [2024]


def test_review_can_be_switched_off(api_client, data_user, indicator):
    settings = SystemSettings.load()
    settings.review_indicator_data = False
    settings.save()
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/indicator-values/",
        {"indicator": indicator.pk, "period_year": 2025, "value": "50"}, format="json",
    )
    assert resp.data["status"] == "approved" and latest(api_client) == "50.0000"
