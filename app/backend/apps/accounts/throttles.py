"""Rate limits before sign-in, per network address.

A ministry office often reaches SPIMIS through one shared address, so these are
sized for an office, not a person. Password guessing is limited by failures: per
account (lockout.py) and, here, per address across all accounts.
"""

from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver
from rest_framework.exceptions import APIException
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class PortalSettingsThrottle(AnonRateThrottle):
    """Every page load reads the portal's name and logo."""

    scope = "portal_settings"


class SignInThrottle(AnonRateThrottle):
    scope = "sign_in"


class FailedSignInThrottle(AnonRateThrottle):
    """Refuses an address after too many failures. Successful sign-ins do not
    count, so this only reads the history; ``record`` adds to it."""

    scope = "failed_sign_in"

    def _load(self, request):
        self.key = self.get_cache_key(request, None)
        self.now = self.timer()
        history = self.cache.get(self.key, []) if self.key else []
        self.history = [t for t in history if t > self.now - self.duration]

    def allow_request(self, request, view):
        if self.rate is None:
            return True
        self._load(request)
        return len(self.history) < self.num_requests or self.throttle_failure()

    def record(self, request):
        if self.rate is None:
            return
        self._load(request)
        if self.key:
            history = [self.now, *self.history][: self.num_requests]
            self.cache.set(self.key, history, self.duration)


@receiver(user_login_failed)
def _count_failure(sender, request=None, **kwargs):
    """Wrong password or wrong 2FA code."""
    if request is not None:
        FailedSignInThrottle().record(request)


class NetworkBusy(APIException):
    status_code = 429
    default_code = "network_busy"

    def __init__(self, wait):
        self.wait = wait  # DRF turns this into the Retry-After header
        minutes = max(1, -(-int(wait or 0) // 60))
        super().__init__(
            f"Too many sign-in attempts from your network. Try again in {minutes} minute(s)."
        )


class SignInLimits:
    """For the views used while signing in."""

    throttle_classes = [SignInThrottle, FailedSignInThrottle, UserRateThrottle]

    def throttled(self, request, wait):
        raise NetworkBusy(wait)
