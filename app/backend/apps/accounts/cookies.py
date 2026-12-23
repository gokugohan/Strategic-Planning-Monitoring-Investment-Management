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


def set_auth_cookies(response, refresh: RefreshToken | str, access: str | None = None):
    if isinstance(refresh, RefreshToken):
        access = access or str(refresh.access_token)
        refresh = str(refresh)
    jwt = settings.SIMPLE_JWT
    response.set_cookie(
        ACCESS_COOKIE, access,
        max_age=int(jwt["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        **_cookie_kwargs(ACCESS_PATH),
    )
    response.set_cookie(
        REFRESH_COOKIE, refresh,
        max_age=int(jwt["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        **_cookie_kwargs(REFRESH_PATH),
    )
    return response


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


class PasswordChangeRequired(exceptions.PermissionDenied):
    default_detail = "Choose your own password before you continue."
    default_code = "password_change_required"


def require_own_password(request, user) -> None:
    """Until a password set by an administrator is replaced, only the pages
    under /api/auth/ (own account, password, sign out) can be used."""
    if user.must_change_password and not request.path.startswith(REFRESH_PATH):
        raise PasswordChangeRequired()


class UnderMaintenance(exceptions.APIException):
    status_code = 503
    default_detail = "The system is under maintenance. Please try again later."
    default_code = "maintenance"


def require_open_system(request, user) -> None:
    """In maintenance mode only administrators can work; others can still
    reach their own account and sign out."""
    from apps.portal.models import SystemSettings

    if request.path.startswith(REFRESH_PATH) or not SystemSettings.maintenance_on():
        return
    if not (user.is_superuser or "system_admin" in user.role_codes):
        raise UnderMaintenance()


class JWTCookieAuthentication(JWTAuthentication):
    """Bearer header first (API clients), then the httpOnly access cookie."""

    def get_validated_token(self, raw_token):
        from .sessions import is_ended

        token = super().get_validated_token(raw_token)
        if is_ended(token):
            raise InvalidToken("This session has ended.")
        return token

    def authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            result = super().authenticate(request)
            if result:
                require_own_password(request, result[0])
                require_open_system(request, result[0])
            return result
        raw = request.COOKIES.get(ACCESS_COOKIE)
        if not raw:
            return None
        try:
            validated = self.get_validated_token(raw)
        except InvalidToken:
            # Expired/invalid cookie = anonymous. Public endpoints keep working;
            # protected ones still answer 401, which makes the client refresh.
            return None
        check_origin(request)
        user = self.get_user(validated)
        require_own_password(request, user)
        require_open_system(request, user)
        return user, validated
