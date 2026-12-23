"""Keycloak sign-in: token validation, account linking, sessions, step-up 2FA.

Tokens are really signed (RS256); only Keycloak's HTTP answers are replaced.
"""

import base64
import json
import time
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.cache import cache
from django.core.management import call_command

from apps.accounts import oidc
from apps.accounts.cookies import ACCESS_COOKIE, REFRESH_COOKIE
from apps.accounts.management.commands.keycloak_sync_users import (
    otp_credential,
    password_credential,
    representation,
)
from apps.accounts.models import User
from apps.common.models import AuditLog

pytestmark = pytest.mark.django_db

ISSUER = "https://id.test/realms/spimis"
FRONTEND = "https://spimis.test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def jwk(key, kid):
    data = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return {**data, "kid": kid, "use": "sig", "alg": "RS256"}


class FakeKeycloak:
    def __init__(self):
        self.keys = [jwk(KEY, "k1")]
        self.calls = []
        self.person = {"sub": "kc-1", "email": "planner@test.tl", "email_verified": True}
        self.acr = "password"
        self.nonce = None
        self.token_error = None
        self.down = False

    def request(self, method, url, fields=None):
        self.calls.append((url.rsplit("/", 1)[1], fields))
        if self.down:
            raise oidc.OIDCUnavailable("down")
        if url.endswith("/certs"):
            return {"keys": self.keys}
        if url.endswith("/logout"):
            return {}
        if self.token_error:
            raise oidc.OIDCRejected(self.token_error)
        return self.tokens()

    def count(self, name):
        return sum(1 for call, _ in self.calls if call == name)

    def token(self, *, key=KEY, kid="k1", alg="RS256", **claims):
        now = int(time.time())
        body = {
            "iss": ISSUER, "aud": "spimis-api", "azp": "spimis", "typ": "Bearer",
            "iat": now, "exp": now + 300, "acr": self.acr, **self.person, **claims,
        }
        body = {k: v for k, v in body.items() if v is not None}
        return jwt.encode(body, key, algorithm=alg, headers={"kid": kid})

    def tokens(self):
        return {
            "access_token": self.token(),
            "id_token": self.token(typ="ID", aud="spimis", nonce=self.nonce),
            "refresh_token": jwt.encode({"iss": ISSUER, "typ": "Refresh"}, "x" * 32, algorithm="HS256"),
            "expires_in": 300,
            "refresh_expires_in": 28800,
        }


@pytest.fixture
def kc(settings, monkeypatch):
    settings.OIDC_ENABLED = True
    settings.LOCAL_LOGIN_ENABLED = False
    settings.OIDC_ISSUER = settings.OIDC_INTERNAL_ISSUER = ISSUER
    settings.OIDC_CLIENT_ID, settings.OIDC_AUDIENCE = "spimis", "spimis-api"
    settings.OIDC_CLIENT_SECRET = "top-secret"
    settings.OIDC_REDIRECT_URI = "https://api.test/api/auth/oidc/callback/"
    settings.FRONTEND_URL = FRONTEND
    cache.clear()
    fake = FakeKeycloak()
    monkeypatch.setattr(oidc, "_request", fake.request)
    yield fake
    cache.clear()


def begin(client, query=""):
    """Start a sign-in; returns the parameters sent to Keycloak."""
    resp = client.get(f"/api/auth/oidc/login/{query}")
    assert resp.status_code == 302 and resp["Location"].startswith(ISSUER)
    return {k: v[0] for k, v in parse_qs(urlsplit(resp["Location"]).query).items()}


def finish(client, kc, params):
    kc.nonce = params["nonce"]
    return client.get("/api/auth/oidc/callback/", {"code": "c", "state": params["state"]})


def sign_in(client, kc, query=""):
    return finish(client, kc, begin(client, query))


def error_of(resp):
    assert resp.status_code == 302 and ACCESS_COOKIE not in resp.cookies
    return parse_qs(urlsplit(resp["Location"]).query)["auth_error"][0]


# --- off by default ----------------------------------------------------------


def test_disabled_by_default(api_client, planner_user):
    assert api_client.get("/api/auth/config/").data == {
        "oidc_enabled": False, "local_login_enabled": True, "account_url": None,
    }
    assert api_client.get("/api/auth/oidc/login/").status_code == 404
    assert api_client.get("/api/auth/oidc/callback/").status_code == 404
    # A Keycloak token means nothing while it is off.
    token = FakeKeycloak().token()
    assert api_client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}").status_code == 401


# --- sign-in -------------------------------------------------------------------


def test_sign_in_uses_pkce_and_sets_httponly_cookies(api_client, kc, planner_user):
    params = begin(api_client, "?next=/dashboard/reports")
    assert params["code_challenge_method"] == "S256" and params["response_type"] == "code"
    assert "client_secret" not in params and "acr_values" not in params

    resp = finish(api_client, kc, params)
    assert resp["Location"] == f"{FRONTEND}/dashboard/reports"
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        cookie = resp.cookies[name]
        assert cookie["httponly"] and cookie["samesite"] == "Lax"
        assert cookie.value not in resp["Location"]
    exchange = next(f for call, f in kc.calls if call == "token")
    assert exchange["code_verifier"] and exchange["client_secret"] == "top-secret"

    me = api_client.get("/api/auth/me/")
    assert me.status_code == 200 and me.data["email"] == planner_user.email
    assert me.data["role_codes"] == ["sector_planner"]
    planner_user.refresh_from_db()
    assert planner_user.keycloak_id == "kc-1" and planner_user.last_login
    assert AuditLog.objects.filter(action__icontains="login", actor=planner_user).exists()


def test_state_nonce_and_single_use(api_client, kc, planner_user):
    params = begin(api_client)
    kc.nonce = params["nonce"]
    assert error_of(api_client.get("/api/auth/oidc/callback/", {"code": "c", "state": "forged"})) == "expired"
    # The failed attempt used up the transaction.
    assert error_of(finish(api_client, kc, params)) == "expired"

    params = begin(api_client)
    kc.nonce = "replayed"
    resp = api_client.get("/api/auth/oidc/callback/", {"code": "c", "state": params["state"]})
    assert error_of(resp) == "expired"
    assert api_client.get("/api/auth/me/").status_code == 401


@pytest.mark.parametrize("target", ["https://evil.test/", "//evil.test", "/\\evil.test", "javascript:alert(1)", "/api/x"])
def test_no_open_redirect(api_client, kc, planner_user, target):
    resp = sign_in(api_client, kc, f"?next={target}")
    assert resp["Location"] == f"{FRONTEND}/dashboard"


def test_keycloak_down_or_cancelled(api_client, kc, planner_user):
    params = begin(api_client)
    kc.down = True
    assert error_of(finish(api_client, kc, params)) == "unavailable"
    kc.down = False
    params = begin(api_client)
    resp = api_client.get("/api/auth/oidc/callback/", {"error": "access_denied", "state": params["state"]})
    assert error_of(resp) == "cancelled"


# --- accounts ----------------------------------------------------------------------


def test_unknown_unverified_or_disabled_people_are_refused(api_client, kc, planner_user):
    kc.person = {"sub": "x", "email": "stranger@test.tl", "email_verified": True}
    assert error_of(sign_in(api_client, kc)) == "no_account"
    assert not User.objects.filter(email="stranger@test.tl").exists()
    assert kc.count("logout") == 1  # the Keycloak session is ended too

    kc.person = {"sub": "x", "email": planner_user.email, "email_verified": False}
    assert error_of(sign_in(api_client, kc)) == "no_account"

    planner_user.is_active = False
    planner_user.save()
    kc.person["email_verified"] = True
    assert error_of(sign_in(api_client, kc)) == "disabled"


def test_linked_account_cannot_be_taken_over_by_email(api_client, kc, planner_user):
    sign_in(api_client, kc)
    api_client.cookies.clear()
    kc.person = {"sub": "kc-2", "email": planner_user.email, "email_verified": True}
    assert error_of(sign_in(api_client, kc)) == "no_account"
    # The id decides, so a changed address in Keycloak still finds the account.
    kc.person = {"sub": "kc-1", "email": "renamed@test.tl", "email_verified": True}
    sign_in(api_client, kc)
    assert api_client.get("/api/auth/me/").data["id"] == planner_user.pk


def test_roles_in_the_token_grant_nothing(api_client, kc, planner_user):
    kc.person["realm_access"] = {"roles": ["system_admin", "admin"]}
    kc.person["is_superuser"] = True
    sign_in(api_client, kc)
    me = api_client.get("/api/auth/me/").data
    assert me["role_codes"] == ["sector_planner"] and not me["is_superuser"]
    assert api_client.get("/api/portal/users/").status_code == 403


# --- token validation ------------------------------------------------------------------


@pytest.fixture
def linked(planner_user):
    planner_user.keycloak_id = "kc-1"
    planner_user.save()
    return planner_user


def status_with(client, token):
    return client.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}").status_code


def test_bearer_token_accepted(api_client, kc, linked):
    assert status_with(api_client, kc.token()) == 200


@pytest.mark.parametrize("claims", [
    {"aud": "account"},                          # meant for another service
    {"aud": None},
    {"typ": "ID"},                               # an ID token is not an access token
    {"exp": int(time.time()) - 60},
    {"exp": None},
    {"sub": None},
    {"sub": "nobody"},
    {"nbf": int(time.time()) + 600},
])
def test_bad_claims_rejected(api_client, kc, linked, claims):
    assert status_with(api_client, kc.token(**claims)) == 401


def test_forged_signatures_rejected(api_client, kc, linked):
    assert status_with(api_client, kc.token(key=OTHER_KEY)) == 401
    # Algorithm confusion: no signature, or HMAC "signed" with public data.
    head = base64.urlsafe_b64encode(b'{"alg":"none","kid":"k1"}').rstrip(b"=").decode()
    assert status_with(api_client, f"{head}.{kc.token().split('.')[1]}.") == 401
    assert status_with(api_client, kc.token(key="k" * 32, alg="HS256")) == 401
    # Another realm of the same server.
    assert status_with(api_client, kc.token(iss="https://id.test/realms/other")) == 401


def test_local_tokens_rejected_when_local_login_is_off(api_client, kc, linked, settings):
    from rest_framework_simplejwt.tokens import RefreshToken

    refresh = RefreshToken.for_user(linked)
    assert status_with(api_client, refresh.access_token) == 401
    api_client.cookies[REFRESH_COOKIE] = str(refresh)
    assert api_client.post("/api/auth/refresh/").status_code == 401
    settings.LOCAL_LOGIN_ENABLED = True
    assert status_with(api_client, refresh.access_token) == 200


def test_key_rotation_without_flooding_keycloak(api_client, kc, linked):
    assert status_with(api_client, kc.token()) == 200
    assert status_with(api_client, kc.token()) == 200
    assert kc.count("certs") == 1  # cached
    for i in range(5):
        assert status_with(api_client, kc.token(kid=f"made-up-{i}")) == 401
    assert kc.count("certs") <= 2
    # A real new key is picked up once the retry window has passed.
    kc.keys.append(jwk(OTHER_KEY, "k2"))
    cache.delete(f"oidc:jwks:{ISSUER}:fetched")
    assert status_with(api_client, kc.token(key=OTHER_KEY, kid="k2")) == 200
    # Known keys keep working while Keycloak is down.
    kc.down = True
    assert status_with(api_client, kc.token()) == 200


def test_cookie_writes_still_need_a_trusted_origin(api_client, kc, linked, settings):
    settings.CORS_ALLOWED_ORIGINS = [FRONTEND]
    sign_in(api_client, kc)
    body = {"full_name": "New Name"}
    assert api_client.patch("/api/auth/me/", body, format="json", HTTP_ORIGIN="https://evil.test").status_code == 403
    assert api_client.patch("/api/auth/me/", body, format="json", HTTP_ORIGIN=FRONTEND).status_code == 200


# --- session -------------------------------------------------------------------------------


def test_refresh_and_logout_go_through_keycloak(api_client, kc, linked):
    sign_in(api_client, kc)
    resp = api_client.post("/api/auth/refresh/")
    assert resp.status_code == 200 and resp.cookies[ACCESS_COOKIE]["httponly"]
    assert set(resp.data) == {"detail"}  # no tokens in the body
    grant = [f for call, f in kc.calls if call == "token"][-1]
    assert grant["grant_type"] == "refresh_token"

    resp = api_client.post("/api/auth/logout/")
    assert resp.status_code == 204 and resp.cookies[ACCESS_COOKIE].value == ""
    assert kc.count("logout") == 1


def test_refresh_when_down_keeps_session_and_when_revoked_ends_it(api_client, kc, linked):
    sign_in(api_client, kc)
    kc.down = True
    resp = api_client.post("/api/auth/refresh/")
    assert resp.status_code == 503 and REFRESH_COOKIE not in resp.cookies
    kc.down = False
    kc.token_error = "invalid_grant"
    resp = api_client.post("/api/auth/refresh/")
    assert resp.status_code == 401 and resp.cookies[REFRESH_COOKIE].value == ""


def test_disabling_a_user_in_spimis_works_at_once(api_client, kc, linked):
    sign_in(api_client, kc)
    User.objects.filter(pk=linked.pk).update(is_active=False)
    assert api_client.get("/api/auth/me/").status_code == 401
    assert api_client.post("/api/auth/refresh/").status_code == 401


# --- second factor ------------------------------------------------------------------------------


def test_admin_is_sent_back_for_a_second_factor(api_client, kc, admin_user):
    kc.person = {"sub": "kc-a", "email": admin_user.email, "email_verified": True}
    resp = sign_in(api_client, kc)
    assert ACCESS_COOKIE not in resp.cookies
    params = {k: v[0] for k, v in parse_qs(urlsplit(resp["Location"]).query).items()}
    assert params["acr_values"] == "mfa"
    # A password-only token is refused everywhere, not only at sign-in.
    assert status_with(api_client, kc.token()) == 401

    kc.acr = "mfa"
    resp = finish(api_client, kc, params)
    assert resp["Location"] == f"{FRONTEND}/dashboard" and ACCESS_COOKIE in resp.cookies
    assert api_client.get("/api/auth/me/").data["mfa_enabled"] is True


def test_admin_without_second_factor_never_gets_in(api_client, kc, admin_user):
    kc.person = {"sub": "kc-a", "email": admin_user.email, "email_verified": True}
    params = {k: v[0] for k, v in parse_qs(urlsplit(sign_in(api_client, kc)["Location"]).query).items()}
    assert error_of(finish(api_client, kc, params)) == "mfa"  # and no endless loop


def test_optional_second_factor_on_and_off(api_client, kc, linked):
    kc.acr = "mfa"
    assert begin(api_client, "?mfa=1")["acr_values"] == "mfa"
    sign_in(api_client, kc, "?mfa=1")
    linked.refresh_from_db()
    assert linked.mfa_enabled
    assert status_with(api_client, kc.token(acr="password")) == 401
    resp = api_client.post("/api/auth/mfa/disable/", {}, format="json", HTTP_ORIGIN="http://testserver")
    assert resp.status_code == 200 and resp.data["user"]["mfa_enabled"] is False


# --- Django keeps no second door open ----------------------------------------------------------------


def test_local_password_endpoints_are_closed(api_client, kc, linked, admin_user):
    login = api_client.post("/api/auth/login/", {"email": linked.email, "password": "pass12345"})
    assert login.status_code == 403 and ACCESS_COOKIE not in login.cookies
    sign_in(api_client, kc)
    origin = {"HTTP_ORIGIN": "http://testserver", "format": "json"}
    for path in ("password/change/", "mfa/setup/", "mfa/enable/", "mfa/recovery-codes/"):
        assert api_client.post(f"/api/auth/{path}", {}, **origin).status_code == 403, path

    api_client.force_authenticate(admin_user)
    resp = api_client.patch(f"/api/portal/users/{linked.pk}/", {"password": "Another-pass-1"}, format="json")
    assert resp.status_code == 400
    assert api_client.post(f"/api/portal/users/{linked.pk}/mfa-reset/").status_code == 409


def test_django_admin_through_keycloak(api_client, kc, linked, admin_user):
    assert error_of(sign_in(api_client, kc, "?next=/console/")) == "no_account"  # not staff
    kc.person = {"sub": "kc-a", "email": admin_user.email, "email_verified": True}
    kc.acr = "mfa"
    resp = sign_in(api_client, kc, "?next=/console/")
    assert resp["Location"] == "/console/" and "sessionid" in resp.cookies
    assert api_client.get("/console/").status_code == 200


# --- moving accounts over -------------------------------------------------------------------------------


def test_existing_password_and_device_are_carried_over(planner_user):
    import hashlib

    from django.contrib.auth.hashers import PBKDF2PasswordHasher

    cred = password_credential(PBKDF2PasswordHasher().encode("pass12345", "somesalt", 1000))
    data, secret = json.loads(cred["credentialData"]), json.loads(cred["secretData"])
    digest = hashlib.pbkdf2_hmac(
        "sha256", b"pass12345", base64.b64decode(secret["salt"]), data["hashIterations"]
    )
    assert base64.b64encode(digest).decode() == secret["value"]
    assert json.loads(otp_credential("ABC")["credentialData"])["secretEncoding"] == "BASE32"

    planner_user.set_unusable_password()
    rep = representation(planner_user)
    assert rep["credentials"] == [] and rep["requiredActions"] == ["UPDATE_PASSWORD"]


def test_no_missing_migration():
    call_command("makemigrations", "accounts", check=True, dry_run=True, verbosity=0)
