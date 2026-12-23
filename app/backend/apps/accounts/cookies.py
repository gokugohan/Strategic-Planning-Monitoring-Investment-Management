"""JWT in httpOnly cookies.

Tokens never reach JavaScript, so an injected script cannot steal a session.
Cookies are HttpOnly, SameSite=Lax and (outside DEBUG) Secure. Because the
browser now sends credentials automatically, state-changing requests that are
authenticated by cookie must also come from a trusted origin (CSRF defence).

Non-browser clients can still send "Authorization: Bearer <token>".
"""

from urllib.parse import urlsplit

from django.conf import settings
from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.tokens import RefreshToken

ACCESS_COOKIE = "spimis_access"
REFRESH_COOKIE = "spimis_refresh"
ACCESS_PATH = "/api/"
REFRESH_PATH = "/api/auth/"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _cookie_kwargs(path: str) -> dict:
    return {
        "httponly": True,
        "secure": not settings.DEBUG,
        "samesite": "Lax",
        "path": path,
        "domain": getattr(settings, "AUTH_COOKIE_DOMAIN", None) or None,
    }


def _set_cookies(response, access: str, access_age: int, refresh: str, refresh_age: int | None):
    response.set_cookie(ACCESS_COOKIE, access, max_age=access_age, **_cookie_kwargs(ACCESS_PATH))
    response.set_cookie(REFRESH_COOKIE, refresh, max_age=refresh_age, **_cookie_kwargs(REFRESH_PATH))
    return response


def set_oidc_cookies(response, tokens: dict):
    """Same cookies, holding Keycloak's tokens for as long as Keycloak says."""
    return _set_cookies(
        response,
        tokens["access_token"], int(tokens["expires_in"]),
        tokens["refresh_token"], int(tokens.get("refresh_expires_in") or 0) or None,
    )


def set_auth_cookies(response, refresh: RefreshToken | str, access: str | None = None):
    if isinstance(refresh, RefreshToken):
        access = access or str(refresh.access_token)
        refresh = str(refresh)
    jwt = settings.SIMPLE_JWT
    return _set_cookies(
        response,
        access, int(jwt["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        refresh, int(jwt["REFRESH_TOKEN_LIFETIME"].total_seconds()),
    )


def clear_auth_cookies(response):
    for name, path in ((ACCESS_COOKIE, ACCESS_PATH), (REFRESH_COOKIE, REFRESH_PATH)):
        kw = _cookie_kwargs(path)
        response.delete_cookie(name, path=kw["path"], domain=kw["domain"], samesite="Lax")
    return response


def trusted_origins() -> set[str]:
    origins = set(getattr(settings, "CORS_ALLOWED_ORIGINS", []))
    origins |= set(getattr(settings, "CSRF_TRUSTED_ORIGINS", []))
    return {o.rstrip("/") for o in origins}


def request_origin(request) -> str | None:
    origin = request.headers.get("Origin")
    if not origin:
        referer = request.headers.get("Referer")
        if referer:
            parts = urlsplit(referer)
            origin = f"{parts.scheme}://{parts.netloc}"
    return origin.rstrip("/") if origin else None


def check_origin(request) -> None:
    """Refuse a cookie-authenticated, state-changing request from another site."""
    if request.method in SAFE_METHODS:
        return
    origin = request_origin(request)
    own = f"{request.scheme}://{request.get_host()}"
    if origin is None or (origin != own and origin not in trusted_origins()):
        raise exceptions.PermissionDenied("Request origin not allowed.")


class JWTCookieAuthentication(JWTAuthentication):
    """Bearer header first (API clients), then the httpOnly access cookie.

    Tokens naming Keycloak as issuer are checked against Keycloak's public keys
    (oidc.py); SPIMIS's own tokens only count while local login is enabled.
    """

    def _user_and_token(self, raw):
        from . import oidc

        token = raw.decode("latin-1") if isinstance(raw, bytes) else raw
        if oidc.issued_by_keycloak(token):
            return oidc.authenticate_access_token(token)
        if not settings.LOCAL_LOGIN_ENABLED:
            raise InvalidToken("Local sessions are disabled.")
        validated = self.get_validated_token(raw)
        return self.get_user(validated), validated

    def authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            raw = self.get_raw_token(header)
            return None if raw is None else self._user_and_token(raw)
        raw = request.COOKIES.get(ACCESS_COOKIE)
        if not raw:
            return None
        try:
            user, token = self._user_and_token(raw)
        except exceptions.AuthenticationFailed:
            # Expired/invalid cookie = anonymous. Public endpoints keep working;
            # protected ones still answer 401, which makes the client refresh.
            return None
        check_origin(request)
        return user, token
