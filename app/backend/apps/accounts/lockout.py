"""Account lockout after repeated failed logins.

Counts consecutive failures per (normalised) email in the shared cache. Once the
limit is reached the account is locked for ACCOUNT_LOCKOUT_SECONDS, whatever the
source IP, so a distributed password-guessing attempt is stopped too. A
successful login clears the counter. Failed attempts are already written to the
audit log by the user_login_failed signal (apps.common.signals).
"""

import math
import time

from django.conf import settings
from django.core.cache import cache


def _key(email: str) -> str:
    return f"login-fail:{(email or '').strip().lower()}"


def _state(email: str) -> dict:
    return cache.get(_key(email)) or {"count": 0, "locked_until": 0}


def seconds_locked(email: str) -> int:
    """Seconds left on the lock for this email, 0 if it is not locked."""
    remaining = _state(email)["locked_until"] - time.time()
    return math.ceil(remaining) if remaining > 0 else 0


def register_failure(email: str) -> int:
    """Record a failed login; returns seconds locked (0 if not locked yet)."""
    window = settings.ACCOUNT_LOCKOUT_SECONDS
    state = _state(email)
    state["count"] += 1
    if state["count"] >= settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS:
        state = {"count": 0, "locked_until": time.time() + window}
    cache.set(_key(email), state, timeout=window)
    return seconds_locked(email)


def clear(email: str) -> None:
    cache.delete(_key(email))
