"""The Django console must be as hard to enter as the main sign-in page."""

import pytest
from django.core.cache import cache

from apps.accounts import mfa
from apps.accounts.throttles import FailedSignInThrottle, SignInThrottle
from apps.common.models import AuditLog

from .tests import _code, _enrol, _login

PAGE = "/console/login/"
PASSWORD = "pass12345"
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def optional_mfa(settings):
    settings.MFA_REQUIRED_FOR_ADMINS = False
    cache.clear()
    yield
    cache.clear()


def sign_in(client, password=PASSWORD, code="", email="admin@test.tl"):
    return client.post(PAGE, {"username": email, "password": password, "code": code})


def inside(client):
    return client.get("/console/").status_code == 200


def refused(resp, text):
    assert resp.status_code == 200, "should show the form again"
    assert text in resp.content.decode()


def test_password_only_when_2fa_is_off(client, admin_user):
    assert b'name="code"' in client.get(PAGE).content
    assert sign_in(client).status_code == 302
    assert inside(client)


def test_lock_is_shared_with_the_main_page(client, api_client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 3
    sign_in(client, "wrong")
    _login(api_client, "wrong")
    refused(sign_in(client, "wrong"), "Too many failed login attempts")
    refused(sign_in(client), "Too many failed login attempts")  # correct password
    assert _login(api_client, PASSWORD).status_code == 429
    assert not inside(client)


def test_successful_sign_in_clears_the_count(client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 2
    for _ in range(3):
        refused(sign_in(client, "wrong"), "Please enter the correct")
        assert sign_in(client).status_code == 302
        client.logout()


def test_2fa_code_is_needed(client, admin_user):
    _enrol(admin_user)
    refused(sign_in(client), "code from your authenticator app")
    refused(sign_in(client, code="000000"), "Invalid or already used code")
    assert not inside(client)
    code = _code(admin_user, 1)
    assert sign_in(client, code=code).status_code == 302
    assert inside(client)
    client.logout()
    refused(sign_in(client, code=code), "Invalid or already used code")  # used once


def test_recovery_code_works_once(client, admin_user):
    code = _enrol(admin_user)[0]
    assert sign_in(client, code=code).status_code == 302
    client.logout()
    refused(sign_in(client, code=code), "Invalid or already used code")


def test_wrong_codes_lock_the_account_and_are_audited(client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 2
    _enrol(admin_user)
    sign_in(client, code="000000")
    refused(sign_in(client, code="000000"), "Too many failed login attempts")
    refused(sign_in(client, code=_code(admin_user, 1)), "Too many failed login attempts")
    assert AuditLog.objects.filter(action=AuditLog.Action.LOGIN_FAILED).count() == 2


def test_a_code_does_not_replace_the_password(client, admin_user):
    _enrol(admin_user)
    refused(sign_in(client, "wrong", _code(admin_user, 1)), "Please enter the correct")


def test_mandatory_2fa_must_be_set_up_first(client, admin_user, settings):
    settings.MFA_REQUIRED_FOR_ADMINS = True
    refused(sign_in(client), "set it up")
    assert not inside(client)
    mfa.start_enrolment(admin_user)  # begun, not confirmed
    refused(sign_in(client, code=_code(admin_user)), "set it up")


@pytest.mark.parametrize("throttle, tries", [(FailedSignInThrottle, 2), (SignInThrottle, 2)])
def test_address_limits_apply(client, admin_user, monkeypatch, throttle, tries):
    monkeypatch.setattr(throttle, "rate", f"{tries}/hour", raising=False)
    for n in range(tries):
        sign_in(client, "wrong", email=f"person{n}@test.tl")
    refused(sign_in(client), "from your network")
    assert not inside(client)


def test_only_staff_may_enter(client, planner_user):
    refused(sign_in(client, email=planner_user.email), "for a staff")


def test_missing_fields_do_not_fail(client, admin_user):
    assert client.post(PAGE, {}).status_code == 200
    assert client.post(PAGE, {"username": "admin@test.tl"}).status_code == 200
