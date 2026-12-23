"""How long a sign-in lasts, and ending it at once.

Access tokens are valid for 15 minutes and are not looked up in the database.
So that signing out, a new password or a deactivated account counts immediately,
the end of a session is remembered in the cache until its last access token has
expired. Refresh tokens are revoked in the database.
"""

import time
import uuid

from django.conf import settings
from django.core.cache import cache
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User

SESSION_START = "session_start"  # claim: when the person signed in
SESSION_ID = "sid"  # claim: the same for all tokens of one sign-in

# They collect data without a connection, for up to a week.
FIELD_ROLES = {"data_provider", "me_officer"}


def new_session(user) -> RefreshToken:
    token = RefreshToken.for_user(user)
    token[SESSION_START] = time.time()
    token[SESSION_ID] = uuid.uuid4().hex
    return token


def session_limits(user) -> tuple[float, float]:
    """(longest duration, longest time without use), in seconds."""
    if not user.is_superuser and user.role_codes and user.role_codes <= FIELD_ROLES:
        return settings.SESSION_MAX_HOURS * 3600, settings.SESSION_IDLE_HOURS * 3600
    return (
        min(settings.OFFICE_SESSION_HOURS, settings.SESSION_MAX_HOURS) * 3600,
        settings.OFFICE_IDLE_MINUTES * 60,
    )


def require_session_age(raw) -> None:
    """Refuse to renew a session that is too old or was not used for too long.
    The browser renews it with the first request after the access token expired,
    so the age of the refresh token is the time without use, plus 15 minutes at
    most."""
    token = RefreshToken(raw)
    user = User.objects.filter(pk=token.get("user_id")).first()
    if user is None:
        return  # refused by the serializer
    longest, idle = session_limits(user)
    idle += settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()
    now = time.time()
    if now - token.get(SESSION_START, token["iat"]) > longest or now - token["iat"] > idle:
        token.blacklist()
        raise TokenError("The session has ended.")


def _remember(key: str, value) -> None:
    lifetime = settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()
    cache.set(key, value, int(lifetime) + 60)


def end_session(token: RefreshToken) -> None:
    """Sign out on one device."""
    token.blacklist()
    if sid := token.get(SESSION_ID):
        _remember(f"session-ended:{sid}", True)


def end_all_sessions(user) -> None:
    """Sign out everywhere. A session started afterwards is not affected."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
    _remember(f"sessions-ended:{user.pk}", time.time())


def is_ended(token) -> bool:
    sid, user_key = f"session-ended:{token.get(SESSION_ID)}", f"sessions-ended:{token.get('user_id')}"
    found = cache.get_many([sid, user_key])
    return sid in found or token.get(SESSION_START, token.get("iat", 0)) <= found.get(user_key, 0)
