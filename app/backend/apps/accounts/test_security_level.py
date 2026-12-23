"""What OWASP ASVS level 2 asks beyond the sign-in itself: sessions that end,
second factors for sensitive roles, notices, and no cached data."""

import io
import time
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.accounts.cookies import ACCESS_COOKIE, REFRESH_COOKIE
from apps.common.uploads import check_upload
from apps.notifications.models import Notification
from apps.rbac.models import Role

from .tests import _code, _enrol, _login, _post

pytestmark = pytest.mark.django_db
NEW = "Tetun-Dili-2030!x"


def signed_in(user):
    client = APIClient()
    assert _login(client, "pass12345", user.email).status_code == 200
    return client


def me(client):
    return client.get("/api/auth/me/").status_code


def events(user):
    return [n.template for n in Notification.objects.filter(recipient=user).order_by("pk")]


# --- a session ends at once ---------------------------------------------------


def test_a_copied_access_token_stops_at_sign_out(planner_user):
    client, other = signed_in(planner_user), signed_in(planner_user)
    thief = APIClient(HTTP_AUTHORIZATION=f"Bearer {client.cookies[ACCESS_COOKIE].value}")
    assert me(thief) == 200
    _post(client, "/api/auth/logout/")
    assert me(thief) == 401
    assert me(other) == 200  # another device stays signed in


def test_renewed_tokens_belong_to_the_same_session(planner_user):
    client = signed_in(planner_user)
    old = APIClient(HTTP_AUTHORIZATION=f"Bearer {client.cookies[ACCESS_COOKIE].value}")
    assert _post(client, "/api/auth/refresh/").status_code == 200
    assert me(client) == 200
    _post(client, "/api/auth/logout/")
    assert me(old) == 401


def test_a_new_password_ends_the_other_devices_at_once(planner_user):
    client, other = signed_in(planner_user), signed_in(planner_user)
    changed = _post(client, "/api/auth/password/change/", {
        "old_password": "pass12345", "new_password": NEW,
    })
    assert changed.status_code == 200
    assert (me(client), me(other)) == (200, 401)


def test_a_reset_by_an_administrator_ends_sessions_at_once(admin_user, planner_user, api_client):
    client = signed_in(planner_user)
    api_client.force_authenticate(admin_user)
    api_client.patch(f"/api/portal/users/{planner_user.pk}/", {"password": NEW}, format="json")
    assert me(client) == 401
    assert events(planner_user) == ["security_password_reset"]


def test_a_change_in_the_console_ends_sessions(admin_user, planner_user, client):
    session = signed_in(planner_user)
    client.force_login(admin_user)
    page = f"/console/accounts/user/{planner_user.pk}/password/"
    changed = client.post(page, {"password1": NEW, "password2": NEW, "usable_password": "true"})
    planner_user.refresh_from_db()
    assert changed.status_code == 302 and planner_user.check_password(NEW)
    assert me(session) == 401


# --- how long it lasts ----------------------------------------------------------


@pytest.mark.parametrize(
    "hours, office, field", [(1.5, 200, 200), (3, 401, 200), (13, 401, 200), (170, 401, 401)]
)
def test_unused_sessions_end_sooner_at_a_desk(planner_user, data_user, monkeypatch, hours, office, field):
    clients = {office: signed_in(planner_user)}, {field: signed_in(data_user)}
    now = time.time()
    monkeypatch.setattr("apps.accounts.sessions.time.time", lambda: now + hours * 3600)
    for case in clients:
        for expected, client in case.items():
            assert _post(client, "/api/auth/refresh/").status_code == expected


def test_a_second_role_makes_it_an_office_account(data_user, monkeypatch):
    data_user.roles.add(Role.objects.get(code="reviewer"))
    client = signed_in(data_user)
    now = time.time()
    monkeypatch.setattr("apps.accounts.sessions.time.time", lambda: now + 3 * 3600)
    assert _post(client, "/api/auth/refresh/").status_code == 401


# --- second factor --------------------------------------------------------------


def test_roles_that_decide_for_the_country_need_a_second_factor(planner_user, settings):
    settings.MFA_REQUIRED_ROLES = ["approver"]
    assert _login(APIClient(), "pass12345", planner_user.email).cookies[ACCESS_COOKIE].value
    planner_user.roles.add(Role.objects.get(code="approver"))
    answer = _login(APIClient(), "pass12345", planner_user.email)
    assert answer.data["mfa_setup_required"] and ACCESS_COOKIE not in answer.cookies
    settings.MFA_REQUIRED_FOR_ADMINS = False  # a local demo
    assert not mfa.mfa_required_for(planner_user)


def test_giving_such_a_role_ends_a_session_without_it(admin_user, planner_user, api_client, settings):
    settings.MFA_REQUIRED_ROLES = ["approver"]
    client = signed_in(planner_user)
    api_client.force_authenticate(admin_user)
    url = f"/api/portal/users/{planner_user.pk}/"
    api_client.patch(url, {"full_name": "X"}, format="json")
    assert me(client) == 200
    api_client.patch(url, {"roles": [Role.objects.get(code="approver").pk]}, format="json")
    assert me(client) == 401


# --- guessing with an open session, and notices ---------------------------------


@pytest.mark.parametrize("path, field", [
    ("password/change/", "old_password"), ("mfa/disable/", "password"),
])
def test_an_open_session_cannot_guess_the_password(planner_user, settings, path, field):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 3
    _enrol(planner_user)
    client = APIClient()
    client.force_authenticate(planner_user)
    data = {field: "wrong", "new_password": NEW, "code": "000000"}
    answers = [_post(client, f"/api/auth/{path}", data).status_code for _ in range(4)]
    assert answers == [400, 400, 429, 429]


def test_people_are_told_about_their_account(planner_user, mailoutbox, settings):
    client = signed_in(planner_user)
    _post(client, "/api/auth/mfa/setup/")
    codes = _post(client, "/api/auth/mfa/enable/", {"code": _code(planner_user)}).data["recovery_codes"]
    planner_user.refresh_from_db()
    assert mfa.use_recovery_code(planner_user, codes[0])
    _post(client, "/api/auth/mfa/disable/", {"password": "pass12345", "code": codes[1]})
    _post(client, "/api/auth/password/change/", {"old_password": "pass12345", "new_password": NEW})
    assert events(planner_user) == [
        "security_mfa_on", "security_recovery_code_used", "security_recovery_code_used",
        "security_mfa_off", "security_password_changed",
    ]
    assert {tuple(m.to) for m in mailoutbox} == {(planner_user.email,)} and len(mailoutbox) == 5
    assert not any(NEW in m.body or codes[0] in m.body for m in mailoutbox)


def test_a_lock_is_told_once_a_day(planner_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 1
    settings.ACCOUNT_LOCKOUT_SECONDS = 1
    for _ in range(2):
        assert _login(APIClient(), "wrong", planner_user.email).status_code == 429
        time.sleep(1.1)
    assert events(planner_user) == ["security_locked"]


# --- answers and uploads ----------------------------------------------------------


def test_answers_are_not_cached_and_have_a_policy(planner_user, client):
    session = signed_in(planner_user)
    for answer in (session.get("/api/project-proposals/"), client.get("/console/login/")):
        assert answer.status_code == 200
        assert "no-store" in answer["Cache-Control"]
        assert "script-src 'self'" in answer["Content-Security-Policy"]
        assert "unsafe-inline" not in answer["Content-Security-Policy"].split("script-src")[1]
    assert session.cookies[REFRESH_COOKIE]["path"] == "/api/auth/"


def test_files_that_unpack_to_something_huge_are_refused():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("a.txt", b"0" * (21 * 1024 * 1024))
    small = SimpleUploadedFile("a.zip", buffer.getvalue())
    assert small.size < 100_000
    with pytest.raises(ValidationError, match="too large"):
        check_upload(small, {"zip"}, 1)
    assert check_upload(small, {"zip"}, 2)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for i in range(10_001):
            z.writestr(str(i), "")
    with pytest.raises(ValidationError, match="too large"):
        check_upload(SimpleUploadedFile("b.zip", buffer.getvalue()), {"zip"}, 25)
