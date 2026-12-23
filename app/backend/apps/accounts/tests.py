import time

import pytest
from django.core.cache import cache

from apps.accounts import mfa
from apps.accounts.cookies import ACCESS_COOKIE, REFRESH_COOKIE

ORIGIN = "http://localhost:3000"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def _login(client, password, email="admin@test.tl"):
    return client.post("/api/auth/login/", {"email": email, "password": password}, format="json")


def _post(client, path, data=None, origin=ORIGIN):
    headers = {"HTTP_ORIGIN": origin} if origin else {}
    return client.post(path, data or {}, format="json", **headers)


def _code(user, offset=0):
    user.refresh_from_db()
    return mfa.code_at(user.mfa_secret, mfa.current_step() + offset)


def _enrol(user):
    """Enable 2FA for a user directly; returns their recovery codes."""
    mfa.start_enrolment(user)
    return mfa.confirm_enrolment(user, _code(user))


# ---------------------------------------------------------------------------
# Login and cookies
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_login_sets_httponly_cookies_and_returns_no_tokens(api_client, planner_user):
    resp = _login(api_client, "pass12345", email="planner@test.tl")
    assert resp.status_code == 200
    assert "access" not in resp.data and "refresh" not in resp.data
    assert resp.data["user"]["email"] == "planner@test.tl"
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        assert resp.cookies[name]["httponly"]
        assert resp.cookies[name]["samesite"] == "Lax"
    assert resp.cookies[REFRESH_COOKIE]["path"] == "/api/auth/"


@pytest.mark.django_db
def test_cookie_session_reaches_protected_endpoint(api_client, planner_user):
    _login(api_client, "pass12345", email="planner@test.tl")
    resp = api_client.get("/api/auth/me/")
    assert resp.status_code == 200
    assert resp.data["email"] == "planner@test.tl"
    assert resp.data["mfa_required"] is False


@pytest.mark.django_db
def test_cookie_write_from_foreign_origin_refused(api_client, planner_user):
    _login(api_client, "pass12345", email="planner@test.tl")
    resp = api_client.patch(
        "/api/auth/me/", {"full_name": "Hacked"}, format="json", HTTP_ORIGIN="https://evil.example"
    )
    assert resp.status_code == 403
    ok = api_client.patch("/api/auth/me/", {"full_name": "Ana"}, format="json", HTTP_ORIGIN=ORIGIN)
    assert ok.status_code == 200


@pytest.mark.django_db
def test_cookie_write_without_origin_refused(api_client, planner_user):
    _login(api_client, "pass12345", email="planner@test.tl")
    resp = api_client.patch("/api/auth/me/", {"full_name": "X"}, format="json")
    assert resp.status_code == 403


@pytest.mark.django_db
def test_expired_cookie_does_not_break_public_endpoint(api_client):
    api_client.cookies[ACCESS_COOKIE] = "not-a-valid-token"
    assert api_client.get("/api/health/").status_code == 200
    assert api_client.get("/api/auth/me/").status_code == 401


@pytest.mark.django_db
def test_refresh_rotates_and_old_refresh_is_revoked(api_client, planner_user):
    _login(api_client, "pass12345", email="planner@test.tl")
    old = api_client.cookies[REFRESH_COOKIE].value
    resp = _post(api_client, "/api/auth/refresh/")
    assert resp.status_code == 200
    assert api_client.cookies[REFRESH_COOKIE].value != old
    api_client.cookies[REFRESH_COOKIE] = old
    assert _post(api_client, "/api/auth/refresh/").status_code == 401


@pytest.mark.django_db
def test_logout_revokes_refresh_and_clears_cookies(api_client, planner_user):
    _login(api_client, "pass12345", email="planner@test.tl")
    refresh = api_client.cookies[REFRESH_COOKIE].value
    resp = _post(api_client, "/api/auth/logout/")
    assert resp.status_code == 204
    assert resp.cookies[ACCESS_COOKIE].value == ""
    api_client.cookies[REFRESH_COOKIE] = refresh
    assert _post(api_client, "/api/auth/refresh/").status_code == 401


@pytest.mark.django_db
def test_login_rejects_bad_credentials(api_client, admin_user):
    assert _login(api_client, "wrong").status_code == 401


@pytest.mark.django_db
def test_me_requires_authentication(api_client):
    assert api_client.get("/api/auth/me/").status_code == 401


@pytest.mark.django_db
def test_me_returns_current_user(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/auth/me/")
    assert resp.status_code == 200
    assert resp.data["email"] == "planner@test.tl"
    assert resp.data["has_national_scope"] is False


@pytest.mark.django_db
def test_successful_login_is_audited(api_client, planner_user):
    from apps.common.models import AuditLog

    _login(api_client, "pass12345", email="planner@test.tl")
    assert AuditLog.objects.filter(action="login", actor=planner_user).exists()


# ---------------------------------------------------------------------------
# Two-factor authentication
# ---------------------------------------------------------------------------


def test_totp_matches_rfc6238_reference_vector():
    # RFC 6238 Appendix B, SHA1, T=59s -> 94287082 (8 digits); 6-digit = 287082
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # base32("12345678901234567890")
    assert mfa.code_at(secret, 59 // 30) == "287082"


@pytest.mark.django_db
def test_admin_without_2fa_must_enrol_before_any_session(api_client, admin_user):
    resp = _login(api_client, "pass12345")
    assert resp.status_code == 200
    assert resp.data["mfa_setup_required"] is True
    assert ACCESS_COOKIE not in resp.cookies
    token = resp.data["mfa_token"]

    setup = _post(api_client, "/api/auth/mfa/setup/", {"mfa_token": token})
    assert setup.status_code == 200
    assert setup.data["otpauth_uri"].startswith("otpauth://totp/SPIMIS:admin%40test.tl?secret=")

    enable = _post(api_client, "/api/auth/mfa/enable/", {"mfa_token": token, "code": _code(admin_user)})
    assert enable.status_code == 200
    assert len(enable.data["recovery_codes"]) == 10
    assert enable.cookies[ACCESS_COOKIE].value
    admin_user.refresh_from_db()
    assert admin_user.mfa_enabled


@pytest.mark.django_db
def test_login_with_2fa_requires_code(api_client, admin_user):
    _enrol(admin_user)
    resp = _login(api_client, "pass12345")
    assert resp.data["mfa_required"] is True
    assert ACCESS_COOKIE not in resp.cookies
    ok = _post(
        api_client, "/api/auth/mfa/verify/", {"mfa_token": resp.data["mfa_token"], "code": _code(admin_user, 1)}
    )
    assert ok.status_code == 200
    assert ok.cookies[ACCESS_COOKIE].value
    assert ok.data["user"]["mfa_enabled"] is True


@pytest.mark.django_db
def test_wrong_code_rejected_and_counts_toward_lockout(api_client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 3
    _enrol(admin_user)
    token = _login(api_client, "pass12345").data["mfa_token"]
    assert _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": token, "code": "000000"}).status_code == 400
    assert _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": token, "code": "000000"}).status_code == 400
    assert _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": token, "code": "000000"}).status_code == 429
    # locked: even a correct code is refused
    resp = _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": token, "code": _code(admin_user, 1)})
    assert resp.status_code == 429


@pytest.mark.django_db
def test_code_cannot_be_replayed(api_client, admin_user):
    _enrol(admin_user)
    code = _code(admin_user, 1)
    t1 = _login(api_client, "pass12345").data["mfa_token"]
    assert _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": t1, "code": code}).status_code == 200
    t2 = _login(api_client, "pass12345").data["mfa_token"]
    assert _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": t2, "code": code}).status_code == 400


@pytest.mark.django_db
def test_recovery_code_works_once(api_client, admin_user):
    codes = _enrol(admin_user)
    t1 = _login(api_client, "pass12345").data["mfa_token"]
    resp = _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": t1, "code": codes[0].upper()})
    assert resp.status_code == 200
    assert resp.data["recovery_codes_remaining"] == 9
    t2 = _login(api_client, "pass12345").data["mfa_token"]
    assert _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": t2, "code": codes[0]}).status_code == 400


@pytest.mark.django_db
def test_pending_token_cannot_be_forged_or_reused_for_setup(api_client, admin_user):
    _enrol(admin_user)
    verify_token = _login(api_client, "pass12345").data["mfa_token"]
    # a verify token is not a setup token
    assert _post(api_client, "/api/auth/mfa/setup/", {"mfa_token": verify_token}).status_code == 401
    bad = _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": "forged", "code": "123456"})
    assert bad.status_code == 401


@pytest.mark.django_db
def test_pending_token_expires(api_client, admin_user, monkeypatch):
    _enrol(admin_user)
    token = _login(api_client, "pass12345").data["mfa_token"]
    real = time.time
    monkeypatch.setattr("django.core.signing.time.time", lambda: real() + mfa.PENDING_TOKEN_MAX_AGE + 5)
    resp = _post(api_client, "/api/auth/mfa/verify/", {"mfa_token": token, "code": _code(admin_user)})
    assert resp.status_code == 401


@pytest.mark.django_db
def test_optional_2fa_for_planner_enable_and_disable(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    setup = _post(api_client, "/api/auth/mfa/setup/")
    assert setup.status_code == 200
    enable = _post(api_client, "/api/auth/mfa/enable/", {"code": _code(planner_user)})
    assert enable.status_code == 200 and len(enable.data["recovery_codes"]) == 10

    wrong_pw = _post(api_client, "/api/auth/mfa/disable/", {"password": "nope", "code": _code(planner_user, 1)})
    assert wrong_pw.status_code == 400
    off = _post(api_client, "/api/auth/mfa/disable/", {"password": "pass12345", "code": _code(planner_user, 1)})
    assert off.status_code == 200
    planner_user.refresh_from_db()
    assert not planner_user.mfa_enabled and planner_user.mfa_secret == ""


@pytest.mark.django_db
def test_admin_cannot_disable_mandatory_2fa(api_client, admin_user):
    _enrol(admin_user)
    api_client.force_authenticate(admin_user)
    resp = _post(api_client, "/api/auth/mfa/disable/", {"password": "pass12345", "code": _code(admin_user, 1)})
    assert resp.status_code == 403


@pytest.mark.django_db
def test_system_admin_can_reset_users_2fa(api_client, admin_user, planner_user):
    _enrol(planner_user)
    api_client.force_authenticate(admin_user)
    resp = _post(api_client, f"/api/portal/users/{planner_user.pk}/mfa-reset/")
    assert resp.status_code == 200
    planner_user.refresh_from_db()
    assert not planner_user.mfa_enabled
    assert not planner_user.mfa_recovery_codes.exists()


@pytest.mark.django_db
def test_planner_cannot_reset_2fa(api_client, admin_user, planner_user):
    api_client.force_authenticate(planner_user)
    assert _post(api_client, f"/api/portal/users/{admin_user.pk}/mfa-reset/").status_code == 403


# ---------------------------------------------------------------------------
# Account lockout
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_account_locks_after_max_failed_attempts(api_client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 3
    assert _login(api_client, "wrong").status_code == 401
    assert _login(api_client, "wrong").status_code == 401
    resp = _login(api_client, "wrong")
    assert resp.status_code == 429
    assert "Too many failed login attempts" in str(resp.data["detail"])


@pytest.mark.django_db
def test_locked_account_refuses_correct_password(api_client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 2
    _login(api_client, "wrong")
    _login(api_client, "wrong")
    assert _login(api_client, "pass12345").status_code == 429


@pytest.mark.django_db
def test_lockout_is_case_insensitive_on_email(api_client, admin_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 2
    _login(api_client, "wrong", email="ADMIN@test.tl")
    _login(api_client, "wrong", email="admin@TEST.tl")
    assert _login(api_client, "pass12345").status_code == 429


@pytest.mark.django_db
def test_successful_login_resets_failure_count(api_client, planner_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 3
    email = "planner@test.tl"
    _login(api_client, "wrong", email=email)
    _login(api_client, "wrong", email=email)
    assert _login(api_client, "pass12345", email=email).status_code == 200
    _login(api_client, "wrong", email=email)
    _login(api_client, "wrong", email=email)
    assert _login(api_client, "pass12345", email=email).status_code == 200


@pytest.mark.django_db
def test_lock_expires(api_client, planner_user, settings, monkeypatch):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 1
    settings.ACCOUNT_LOCKOUT_SECONDS = 60
    email = "planner@test.tl"
    _login(api_client, "wrong", email=email)
    assert _login(api_client, "pass12345", email=email).status_code == 429
    real = time.time
    monkeypatch.setattr("apps.accounts.lockout.time.time", lambda: real() + 61)
    assert _login(api_client, "pass12345", email=email).status_code == 200


# ---------------------------------------------------------------------------
# Password change
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_change_password_enforces_password_rules(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    resp = _post(api_client, "/api/auth/password/change/", {"old_password": "pass12345", "new_password": "1"})
    assert resp.status_code == 400
    assert "new_password" in resp.data
    admin_user.refresh_from_db()
    assert admin_user.check_password("pass12345")


@pytest.mark.django_db
def test_change_password_ends_other_sessions_keeps_this_one(api_client, planner_user):
    from rest_framework.test import APIClient

    other_device = APIClient()
    _login(other_device, "pass12345", email="planner@test.tl")

    _login(api_client, "pass12345", email="planner@test.tl")
    resp = _post(
        api_client,
        "/api/auth/password/change/",
        {"old_password": "pass12345", "new_password": "Tetun-Dili-2030!x"},
    )
    assert resp.status_code == 200
    assert _post(other_device, "/api/auth/refresh/").status_code == 401
    assert _post(api_client, "/api/auth/refresh/").status_code == 200


@pytest.mark.django_db
def test_admin_set_password_must_pass_rules(api_client, admin_user, planner_user):
    api_client.force_authenticate(admin_user)
    resp = api_client.patch(f"/api/portal/users/{planner_user.pk}/", {"password": "123"}, format="json")
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# MFA_REQUIRED_FOR_ADMINS switch
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_admin_2fa_can_be_made_optional_by_setting(api_client, admin_user, settings):
    settings.MFA_REQUIRED_FOR_ADMINS = False
    resp = _login(api_client, "pass12345")
    assert resp.status_code == 200
    assert "mfa_setup_required" not in resp.data
    assert resp.cookies[ACCESS_COOKIE].value
    assert resp.data["user"]["mfa_required"] is False


@pytest.mark.django_db
def test_admin_who_enabled_2fa_still_needs_code_when_optional(api_client, admin_user, settings):
    settings.MFA_REQUIRED_FOR_ADMINS = False
    _enrol(admin_user)
    resp = _login(api_client, "pass12345")
    assert resp.data["mfa_required"] is True
    assert ACCESS_COOKIE not in resp.cookies


@pytest.mark.django_db
def test_admin_may_disable_own_2fa_when_optional(api_client, admin_user, settings):
    settings.MFA_REQUIRED_FOR_ADMINS = False
    _enrol(admin_user)
    api_client.force_authenticate(admin_user)
    resp = _post(api_client, "/api/auth/mfa/disable/", {"password": "pass12345", "code": _code(admin_user, 1)})
    assert resp.status_code == 200


def test_system_check_warns_when_admin_2fa_off_in_production(settings):
    from apps.accounts.checks import mfa_policy_check

    settings.MFA_REQUIRED_FOR_ADMINS = False
    settings.DEBUG = False
    assert [w.id for w in mfa_policy_check(None)] == ["spimis.W001"]
    settings.MFA_REQUIRED_FOR_ADMINS = True
    assert mfa_policy_check(None) == []


@pytest.mark.django_db
def test_session_ends_at_its_longest_duration(api_client, planner_user, settings):
    _login(api_client, "pass12345", planner_user.email)
    assert _post(api_client, "/api/auth/refresh/", {}).status_code == 200
    settings.SESSION_MAX_HOURS = 0
    time.sleep(1.1)
    assert _post(api_client, "/api/auth/refresh/", {}).status_code == 401


@pytest.mark.django_db
def test_two_factor_secret_is_encrypted_in_the_database(planner_user, settings):
    from django.db import connection

    secret = mfa.start_enrolment(planner_user)
    with connection.cursor() as cursor:
        cursor.execute("SELECT mfa_secret FROM accounts_user WHERE id = %s", [planner_user.pk])
        stored = cursor.fetchone()[0]
    assert stored.startswith("enc1:") and secret not in stored
    planner_user.refresh_from_db()
    assert planner_user.mfa_secret == secret

    # After a change of key the former one still reads it, if it was kept.
    settings.SECRET_KEY_FALLBACKS, settings.SECRET_KEY = [settings.SECRET_KEY], "k" * 60
    planner_user.refresh_from_db()
    assert planner_user.mfa_secret == secret
    settings.SECRET_KEY_FALLBACKS = []
    planner_user.refresh_from_db()
    assert planner_user.mfa_secret == ""
