"""Sign-in to the Django console (/console/).

Django's own form checks only the password. This one adds what the main sign-in
page has: the account lock (shared with it), the limits per network address and
two-factor authentication.
"""

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.signals import user_login_failed
from django.core.exceptions import ValidationError

from . import lockout, mfa
from .throttles import FailedSignInThrottle, SignInThrottle


def _minutes(seconds) -> int:
    return max(1, -(-int(seconds or 0) // 60))


class ConsoleLoginForm(AdminAuthenticationForm):
    code = forms.CharField(
        label="Authentication code",
        max_length=32,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code"}),
        help_text="From your authenticator app, or a recovery code. "
        "Leave empty if you do not use two-factor authentication.",
    )

    def clean(self):
        self._check_address()
        email = self.cleaned_data.get("username") or ""
        self._check_lock(email)
        try:
            cleaned = super().clean()  # password and staff status; sets user_cache
        except ValidationError:
            self._register_failure(email)
            raise
        if self.user_cache is not None:
            self._check_second_factor(self.user_cache)
            lockout.clear(email)
        return cleaned

    def _check_address(self):
        for throttle in (SignInThrottle(), FailedSignInThrottle()):
            if not throttle.allow_request(self.request, None):
                raise ValidationError(
                    "Too many sign-in attempts from your network. "
                    f"Try again in {_minutes(throttle.wait())} minute(s).",
                    code="network_busy",
                )

    def _check_lock(self, email):
        seconds = lockout.seconds_locked(email)
        if seconds:
            raise ValidationError(
                f"Too many failed login attempts. Try again in {_minutes(seconds)} minute(s).",
                code="account_locked",
            )

    def _register_failure(self, email):
        lockout.register_failure(email)
        self._check_lock(email)

    def _check_second_factor(self, user):
        if not user.mfa_enabled:
            if mfa.mfa_required_for(user):
                raise ValidationError(
                    "Your role requires two-factor authentication. Sign in on the main "
                    "SPIMIS page first to set it up.",
                    code="mfa_setup_required",
                )
            return
        code = self.cleaned_data.get("code")
        if not code:
            raise ValidationError(
                "Enter your password again with the code from your authenticator app.",
                code="mfa_required",
            )
        if not mfa.verify_second_factor(user, code):
            # Same record as on the main page: audit log and address limit.
            user_login_failed.send(
                sender=user.__class__,
                credentials={"email": user.email, "reason": "invalid 2FA code"},
                request=self.request,
            )
            self._register_failure(user.email)
            raise ValidationError("Invalid or already used code.", code="mfa_invalid")
