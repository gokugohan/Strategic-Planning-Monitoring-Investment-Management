"""Keycloak as identity provider (OpenID Connect).

Django is the confidential OIDC client. The browser only ever holds httpOnly
cookies (cookies.py); it never sees a token or the client secret.

Keycloak answers "who is this, and how strongly did they sign in?". What the
person may do stays in Django: ministry, roles and permissions are read from
the User row on every request and never from token claims.
"""

import base64
import hashlib
import json
import logging
import secrets
from urllib.parse import urlencode

import jwt
import urllib3
from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import AuthenticationFailed

from .mfa import mfa_required_for
from .models import User

log = logging.getLogger(__name__)

ALGORITHMS = ["RS256"]  # never taken from the token
LEEWAY = 10
ACR_MFA = "mfa"  # realm attribute acr.loa.map: password=1, mfa=2
JWKS_TTL = 3600
JWKS_RETRY = 30  # at most one refetch per 30 s for unknown key ids

_http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=3, read=10), retries=False)


class OIDCUnavailable(Exception):
    """Keycloak could not be reached or answered with a server error."""


class OIDCRejected(Exception):
    """Keycloak refused the code or refresh token."""


class KeycloakClaims(dict):
    """Validated access-token claims; ``request.auth`` for Keycloak sessions."""

    @property
    def has_mfa(self) -> bool:
        return self.get("acr") == ACR_MFA


# --- endpoints ----------------------------------------------------------------


def _public(name: str) -> str:
    return f"{settings.OIDC_ISSUER}/protocol/openid-connect/{name}"


def _internal(name: str) -> str:
    """Server-to-server address, which inside Docker differs from the browser's."""
    return f"{settings.OIDC_INTERNAL_ISSUER}/protocol/openid-connect/{name}"


def _request(method: str, url: str, fields: dict | None = None) -> dict:
    kwargs = {}
    if fields is not None:
        kwargs = {
            "body": urlencode(fields),
            "headers": {"Content-Type": "application/x-www-form-urlencoded"},
        }
    try:
        resp = _http.request(method, url, redirect=False, **kwargs)
    except urllib3.exceptions.HTTPError as exc:
        raise OIDCUnavailable(str(exc)) from exc
    if resp.status >= 500:
        raise OIDCUnavailable(f"HTTP {resp.status}")
    try:
        data = json.loads(resp.data) if resp.data else {}
    except ValueError as exc:
        raise OIDCUnavailable("unexpected response") from exc
    if resp.status >= 400:
        error = str(data.get("error", ""))
        if error in ("invalid_client", "unauthorized_client") or resp.status == 404:
            # Our configuration is wrong, not the user's session.
            log.error("Keycloak refused this application: HTTP %s %s", resp.status, error)
            raise OIDCUnavailable(error or f"HTTP {resp.status}")
        raise OIDCRejected(error or f"HTTP {resp.status}")
    return data


def _client_fields() -> dict:
    return {"client_id": settings.OIDC_CLIENT_ID, "client_secret": settings.OIDC_CLIENT_SECRET}


# --- authorization request ------------------------------------------------------


def new_transaction(next_path: str, *, mfa: bool = False) -> dict:
    """Per-login secrets, kept in a signed httpOnly cookie until the callback."""
    return {
        "state": secrets.token_urlsafe(32),
        "nonce": secrets.token_urlsafe(32),
        "verifier": secrets.token_urlsafe(64),
        "next": next_path,
        "mfa": mfa,
    }


def authorization_url(tx: dict, *, locale: str = "") -> str:
    challenge = base64.urlsafe_b64encode(hashlib.sha256(tx["verifier"].encode()).digest())
    params = {
        "response_type": "code",
        "client_id": settings.OIDC_CLIENT_ID,
        "redirect_uri": settings.OIDC_REDIRECT_URI,
        "scope": "openid email profile",
        "state": tx["state"],
        "nonce": tx["nonce"],
        "code_challenge": challenge.rstrip(b"=").decode(),
        "code_challenge_method": "S256",
    }
    if tx["mfa"]:
        params["acr_values"] = ACR_MFA
    if locale:
        params["ui_locales"] = locale
    return f"{_public('auth')}?{urlencode(params)}"


# --- token endpoint ---------------------------------------------------------------


def exchange_code(code: str, verifier: str) -> dict:
    return _request("POST", _internal("token"), {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.OIDC_REDIRECT_URI,
        "code_verifier": verifier,
        **_client_fields(),
    })


def refresh(refresh_token: str) -> dict:
    return _request("POST", _internal("token"), {
        "grant_type": "refresh_token", "refresh_token": refresh_token, **_client_fields(),
    })


def end_session(refresh_token: str) -> None:
    """End the Keycloak session itself, so "sign in" asks for the password again."""
    try:
        _request("POST", _internal("logout"), {"refresh_token": refresh_token, **_client_fields()})
    except OIDCRejected:
        pass  # already ended
    except OIDCUnavailable as exc:
        log.warning("Could not end the Keycloak session: %s", exc)


# --- token validation -------------------------------------------------------------


def _signing_key(kid: str):
    """Public key for ``kid`` from the realm's JWKS (cached). An unknown id
    triggers a refetch, for key rotation, but rate-limited: otherwise made-up
    ids would turn every request into a call to Keycloak."""
    cache_key = f"oidc:jwks:{settings.OIDC_ISSUER}"
    keys = cache.get(cache_key) or {}
    if kid not in keys and cache.add(f"{cache_key}:fetched", 1, JWKS_RETRY):
        try:
            data = _request("GET", _internal("certs"))
        except (OIDCUnavailable, OIDCRejected):
            cache.delete(f"{cache_key}:fetched")
            if not keys:
                raise OIDCUnavailable("signing keys") from None
        else:
            keys = {
                k["kid"]: k for k in data.get("keys", [])
                if k.get("kid") and k.get("kty") == "RSA" and k.get("use", "sig") == "sig"
            }
            cache.set(cache_key, keys, JWKS_TTL)
    if kid not in keys:
        raise jwt.InvalidTokenError("unknown signing key")
    return jwt.PyJWK(keys[kid], algorithm="RS256").key


def _decode(token: str, *, audience: str, typ: str) -> dict:
    kid = jwt.get_unverified_header(token).get("kid")
    if not isinstance(kid, str):
        raise jwt.InvalidTokenError("no key id")
    claims = jwt.decode(
        token,
        _signing_key(kid),
        algorithms=ALGORITHMS,
        audience=audience,
        issuer=settings.OIDC_ISSUER,
        leeway=LEEWAY,
        options={"require": ["exp", "iat", "iss", "aud", "sub"]},
    )
    if claims.get("typ") != typ:  # an ID token is not an access token
        raise jwt.InvalidTokenError("wrong token type")
    return claims


def decode_access_token(token: str) -> KeycloakClaims:
    return KeycloakClaims(_decode(token, audience=settings.OIDC_AUDIENCE, typ="Bearer"))


def decode_id_token(token: str, nonce: str) -> dict:
    claims = _decode(token, audience=settings.OIDC_CLIENT_ID, typ="ID")
    if claims.get("azp", settings.OIDC_CLIENT_ID) != settings.OIDC_CLIENT_ID:
        raise jwt.InvalidTokenError("issued to another client")
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise jwt.InvalidTokenError("nonce mismatch")
    return claims


def issued_by_keycloak(token: str) -> bool:
    """Routing only (unverified): should this token be checked against Keycloak?"""
    if not settings.OIDC_ENABLED:
        return False
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.InvalidTokenError:
        return False
    return claims.get("iss") == settings.OIDC_ISSUER


# --- users ------------------------------------------------------------------------


def needs_mfa(user) -> bool:
    return user.mfa_enabled or mfa_required_for(user)


def user_for_claims(claims: dict) -> User | None:
    return User.objects.filter(keycloak_id=claims["sub"]).first()


def link_user(claims: dict) -> User | None:
    """The SPIMIS account for a sign-in. The first time, an account is matched
    by e-mail, only if Keycloak has verified the address and the account is
    not already tied to someone else. Unknown people get no account."""
    user = user_for_claims(claims)
    if user is not None:
        return user
    email = str(claims.get("email") or "")
    if not email or claims.get("email_verified") is not True:
        return None
    matches = list(User.objects.filter(email__iexact=email)[:2])
    if len(matches) != 1 or matches[0].keycloak_id:
        return None
    user = matches[0]
    # Conditional update: two first sign-ins at once cannot both claim it.
    if not User.objects.filter(pk=user.pk, keycloak_id=None).update(keycloak_id=claims["sub"]):
        return None
    user.refresh_from_db()
    return user


def authenticate_access_token(token: str) -> tuple[User, KeycloakClaims]:
    """Validate a Keycloak access token and load its user, or raise
    AuthenticationFailed."""
    try:
        claims = decode_access_token(token)
    except (jwt.InvalidTokenError, jwt.PyJWKError) as exc:
        raise AuthenticationFailed("Invalid or expired token.") from exc
    except OIDCUnavailable as exc:
        log.error("Cannot validate tokens, Keycloak signing keys unavailable: %s", exc)
        raise AuthenticationFailed("The sign-in service is unavailable.") from exc
    user = user_for_claims(claims)
    if user is None or not user.is_active:
        raise AuthenticationFailed("No active account for this token.")
    if needs_mfa(user) and not claims.has_mfa:
        raise AuthenticationFailed("Two-factor authentication is required.", code="mfa_required")
    return user, claims
