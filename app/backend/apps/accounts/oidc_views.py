"""Keycloak sign-in endpoints.

  GET /api/auth/config/          which sign-in methods the login page offers
  GET /api/auth/oidc/login/      -> Keycloak (?next=/path, ?mfa=1 for step-up)
  GET /api/auth/oidc/callback/   <- Keycloak; sets the session cookies

Refresh and logout keep their existing URLs (views.py).
"""

import logging
import secrets
from urllib.parse import urlencode

import jwt
from django.conf import settings
from django.contrib.auth import login as django_login
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core import signing
from django.http import Http404, HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response

from . import oidc
from .cookies import set_oidc_cookies
from .views import PublicAuthView

log = logging.getLogger(__name__)

TX_COOKIE = "spimis_oidc"
TX_PATH = "/api/auth/oidc/"
TX_AGE = 15 * 60
TX_SALT = "spimis.accounts.oidc"
CONSOLE = "/console/"
LOCALES = {"en", "pt", "tet"}


def safe_next(value: str) -> str:
    """Only paths within the application: no open redirects."""
    if (
        value
        and value.startswith("/")
        and not value.startswith("/api/")
        and url_has_allowed_host_and_scheme(value, allowed_hosts=None)
    ):
        return value
    return "/dashboard"


def _tx_cookie_kwargs() -> dict:
    # Lax, not Strict: the callback is a top-level navigation from Keycloak.
    return {"path": TX_PATH, "samesite": "Lax"}


def _to_keycloak(tx: dict, locale: str = ""):
    response = HttpResponseRedirect(oidc.authorization_url(tx, locale=locale))
    response.set_cookie(
        TX_COOKIE, signing.dumps(tx, salt=TX_SALT), max_age=TX_AGE,
        httponly=True, secure=not settings.DEBUG, **_tx_cookie_kwargs(),
    )
    response["Cache-Control"] = "no-store"
    return response


def _finish(url: str):
    response = HttpResponseRedirect(url)
    response.delete_cookie(TX_COOKIE, **_tx_cookie_kwargs())
    response["Cache-Control"] = "no-store"
    return response


def _failed(code: str):
    return _finish(f"{settings.FRONTEND_URL}/login?{urlencode({'auth_error': code})}")


class SignInStepView(PublicAuthView):
    """No per-address limit: a whole ministry can share one address. These steps
    check no passwords (Keycloak does, with its own lockout), and the callback
    calls Keycloak only for a sign-in this server started."""

    throttle_classes = []


class AuthConfigView(SignInStepView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response({
            "oidc_enabled": settings.OIDC_ENABLED,
            "local_login_enabled": settings.LOCAL_LOGIN_ENABLED,
            "account_url": f"{settings.OIDC_ISSUER}/account/" if settings.OIDC_ENABLED else None,
        })


class OIDCLoginView(SignInStepView):
    @extend_schema(responses={302: None})
    def get(self, request):
        if not settings.OIDC_ENABLED:
            raise Http404
        tx = oidc.new_transaction(
            safe_next(request.query_params.get("next", "")), mfa=request.query_params.get("mfa") == "1"
        )
        locale = request.query_params.get("locale", "")
        return _to_keycloak(tx, locale if locale in LOCALES else "")


class OIDCCallbackView(SignInStepView):
    @extend_schema(responses={302: None})
    def get(self, request):
        if not settings.OIDC_ENABLED:
            raise Http404
        try:
            tx = signing.loads(request.COOKIES.get(TX_COOKIE, ""), salt=TX_SALT, max_age=TX_AGE)
        except signing.BadSignature:  # missing, altered or expired
            return _failed("expired")
        if not secrets.compare_digest(
            request.query_params.get("state", "").encode(), tx["state"].encode()
        ):
            return _failed("expired")
        code = request.query_params.get("code")
        if not code:
            return _failed("cancelled")

        try:
            tokens = oidc.exchange_code(code, tx["verifier"])
            identity = oidc.decode_id_token(tokens["id_token"], tx["nonce"])
            claims = oidc.decode_access_token(tokens["access_token"])
        except oidc.OIDCUnavailable:
            log.exception("Keycloak unavailable during sign-in")
            return _failed("unavailable")
        except (oidc.OIDCRejected, jwt.InvalidTokenError, jwt.PyJWKError, KeyError) as exc:
            log.warning("Keycloak sign-in rejected: %s", exc)
            return _failed("expired")
        if claims["sub"] != identity["sub"]:
            return _failed("expired")

        user = oidc.link_user(identity)
        if user is None or not user.is_active:
            return self._refuse(request, identity, tokens, "disabled" if user else "no_account")

        if oidc.needs_mfa(user) and not claims.has_mfa:
            if tx["mfa"]:
                return self._refuse(request, identity, tokens, "mfa")
            # Password done; go back to Keycloak for the second factor.
            return _to_keycloak(oidc.new_transaction(tx["next"], mfa=True))
        if claims.has_mfa and not user.mfa_enabled:
            user.mfa_enabled = True  # from now on always ask this user
            user.save(update_fields=["mfa_enabled"])

        if tx["next"].startswith(CONSOLE):
            if not user.is_staff:
                return self._refuse(request, identity, tokens, "no_account")
            # The Django admin uses its own session; this also records the login.
            django_login(request._request, user, backend="django.contrib.auth.backends.ModelBackend")
            request._request.session.set_expiry(0)
            return set_oidc_cookies(_finish(tx["next"]), tokens)

        user_logged_in.send(sender=user.__class__, request=request, user=user)
        return set_oidc_cookies(_finish(settings.FRONTEND_URL + tx["next"]), tokens)

    @staticmethod
    def _refuse(request, identity, tokens, code):
        """Record it, and end the Keycloak session so another account can be used."""
        user_login_failed.send(
            sender=OIDCCallbackView,
            credentials={"email": identity.get("email", ""), "reason": f"keycloak: {code}"},
            request=request,
        )
        if tokens.get("refresh_token"):
            oidc.end_session(tokens["refresh_token"])
        return _failed(code)


def console_login(request):
    """Django admin sign-in through Keycloak instead of a local password."""
    target = request.GET.get("next") or CONSOLE
    if not target.startswith(CONSOLE):
        target = CONSOLE
    return HttpResponseRedirect("/api/auth/oidc/login/?" + urlencode({"next": target}))
