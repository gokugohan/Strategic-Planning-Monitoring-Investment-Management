"""Limits before sign-in: generous for a shared office, tight for guessing."""

import pytest
from django.core.cache import cache
from rest_framework.settings import api_settings

from apps.accounts.throttles import FailedSignInThrottle, PortalSettingsThrottle, SignInThrottle
from apps.common.models import AuditLog

LOGIN = "/api/auth/login/"
SETTINGS = "/api/portal/settings/public/"
OFFICE, ELSEWHERE = "10.0.0.1", "10.0.0.2"
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clean_cache():
    cache.clear()
    yield
    cache.clear()


def login(client, email, password="wrong", ip=OFFICE, **headers):
    return client.post(
        LOGIN, {"email": email, "password": password}, format="json", REMOTE_ADDR=ip, **headers
    )


def test_failures_across_accounts_block_the_address(api_client, planner_user, monkeypatch):
    monkeypatch.setattr(FailedSignInThrottle, "rate", "3/hour", raising=False)
    for n in range(3):
        assert login(api_client, f"person{n}@test.tl").status_code == 401
    resp = login(api_client, planner_user.email, "pass12345")
    assert resp.status_code == 429
    assert "from your network" in resp.data["detail"]
    assert int(resp["Retry-After"]) > 3000
    # Other places are not affected.
    assert login(api_client, planner_user.email, "pass12345", ELSEWHERE).status_code == 200


def test_successful_sign_ins_do_not_count_as_failures(api_client, planner_user, monkeypatch):
    monkeypatch.setattr(FailedSignInThrottle, "rate", "2/hour", raising=False)
    for _ in range(5):
        assert login(api_client, planner_user.email, "pass12345").status_code == 200


def test_wrong_2fa_codes_count(api_client, planner_user, monkeypatch):
    from apps.accounts import mfa

    monkeypatch.setattr(FailedSignInThrottle, "rate", "1/hour", raising=False)
    mfa.start_enrolment(planner_user)
    planner_user.mfa_enabled = True
    planner_user.save()
    token = login(api_client, planner_user.email, "pass12345").data["mfa_token"]
    body = {"mfa_token": token, "code": "000000"}
    codes = [
        api_client.post("/api/auth/mfa/verify/", body, format="json", REMOTE_ADDR=OFFICE)
        for _ in range(2)
    ]
    assert [r.status_code for r in codes] == [400, 429]


def test_sign_in_and_settings_have_separate_limits(api_client, planner_user, monkeypatch):
    monkeypatch.setattr(PortalSettingsThrottle, "rate", "2/min", raising=False)
    monkeypatch.setattr(SignInThrottle, "rate", "1/min", raising=False)
    codes = [api_client.get(SETTINGS, REMOTE_ADDR=OFFICE).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert login(api_client, planner_user.email, "pass12345").status_code == 200
    assert login(api_client, planner_user.email, "pass12345").status_code == 429


@pytest.mark.parametrize("proxies, expected", [(0, OFFICE), (1, "203.0.113.9")])
def test_a_made_up_forwarded_address_is_ignored(
    api_client, planner_user, monkeypatch, proxies, expected
):
    """The client wrote 1.1.1.x; our proxy, if there is one, appended the real one."""
    monkeypatch.setattr(api_settings, "NUM_PROXIES", proxies)
    monkeypatch.setattr(FailedSignInThrottle, "rate", "2/hour", raising=False)
    codes = [
        login(
            api_client, f"p{n}@test.tl", HTTP_X_FORWARDED_FOR=f"1.1.1.{n}, 203.0.113.9"
        ).status_code
        for n in range(3)
    ]
    assert codes == [401, 401, 429]
    failed = AuditLog.objects.filter(action=AuditLog.Action.LOGIN_FAILED)
    assert set(failed.values_list("ip_address", flat=True)) == {expected}
