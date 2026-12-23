"""Two-factor authentication: TOTP (RFC 6238) codes and recovery codes.

TOTP is implemented with the standard library (HMAC-SHA1, 30-second steps,
6 digits), the parameters every authenticator app (Google/Microsoft
Authenticator, Authy, FreeOTP) uses by default.

Policy: 2FA is required for system administrators, superusers and the roles in
MFA_REQUIRED_ROLES (unless MFA_REQUIRED_FOR_ADMINS=false), optional for everyone else. A user who must have 2FA but has not enrolled is sent through
enrolment at login before any session is issued.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.db import transaction
from django.utils import timezone

from .notices import security_notice

STEP_SECONDS = 30
DIGITS = 6
VALID_WINDOW = 1  # accept one step either side for clock drift
ISSUER = "SPIMIS"
RECOVERY_CODE_COUNT = 10
PENDING_TOKEN_MAX_AGE = 5 * 60
_PENDING_SALT = "spimis.accounts.mfa.pending"


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------


def mfa_required_for(user) -> bool:
    if not settings.MFA_REQUIRED_FOR_ADMINS:
        return False
    return bool(user.is_superuser or (user.role_codes & {"system_admin", *settings.MFA_REQUIRED_ROLES}))


# ---------------------------------------------------------------------------
# TOTP
# ---------------------------------------------------------------------------


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _hotp(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**DIGITS).zfill(DIGITS)


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // STEP_SECONDS)


def code_at(secret: str, step: int) -> str:
    return _hotp(secret, step)


def provisioning_uri(user, secret: str) -> str:
    label = quote(f"{ISSUER}:{user.email}", safe=":")
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={quote(ISSUER)}"
        f"&algorithm=SHA1&digits={DIGITS}&period={STEP_SECONDS}"
    )


def _normalise(code: str) -> str:
    return "".join(ch for ch in str(code or "") if ch.isalnum()).lower()


def verify_totp(user, code: str) -> bool:
    """Check a TOTP code; each code can be used only once (replay protection)."""
    code = _normalise(code)
    if not user.mfa_secret or len(code) != DIGITS or not code.isdigit():
        return False
    now = current_step()
    for step in range(now - VALID_WINDOW, now + VALID_WINDOW + 1):
        if step <= user.mfa_last_step:
            continue
        if hmac.compare_digest(code_at(user.mfa_secret, step), code):
            # Conditional update: two simultaneous requests with the same code
            # cannot both succeed.
            won = type(user).objects.filter(pk=user.pk, mfa_last_step__lt=step).update(
                mfa_last_step=step
            )
            if won:
                user.mfa_last_step = step
            return bool(won)
    return False


# ---------------------------------------------------------------------------
# Recovery codes
# ---------------------------------------------------------------------------


def _new_recovery_code() -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"  # no look-alike characters
    raw = "".join(secrets.choice(alphabet) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


@transaction.atomic
def regenerate_recovery_codes(user) -> list[str]:
    from .models import MFARecoveryCode

    user.mfa_recovery_codes.all().delete()
    codes = [_new_recovery_code() for _ in range(RECOVERY_CODE_COUNT)]
    MFARecoveryCode.objects.bulk_create(
        MFARecoveryCode(user=user, code_hash=make_password(_normalise(c))) for c in codes
    )
    return codes


def use_recovery_code(user, code: str) -> bool:
    code = _normalise(code)
    if len(code) != 10:
        return False
    for rc in user.mfa_recovery_codes.filter(used_at__isnull=True):
        if check_password(code, rc.code_hash):
            won = type(rc).objects.filter(pk=rc.pk, used_at__isnull=True).update(
                used_at=timezone.now()
            )
            if won:
                security_notice(user, "recovery_code_used")
            return bool(won)
    return False


def remaining_recovery_codes(user) -> int:
    return user.mfa_recovery_codes.filter(used_at__isnull=True).count()


def verify_second_factor(user, code: str) -> bool:
    """A TOTP code, or failing that an unused recovery code."""
    return verify_totp(user, code) or use_recovery_code(user, code)


# ---------------------------------------------------------------------------
# Enrolment / reset
# ---------------------------------------------------------------------------


def start_enrolment(user) -> str:
    """Create a fresh, not-yet-active secret (replaces any unconfirmed one)."""
    if user.mfa_enabled:
        raise ValueError("Two-factor authentication is already enabled.")
    user.mfa_secret = new_secret()
    user.mfa_last_step = 0
    user.save(update_fields=["mfa_secret", "mfa_last_step"])
    return user.mfa_secret


def confirm_enrolment(user, code: str) -> list[str] | None:
    """Activate 2FA if the code matches the pending secret; returns recovery codes."""
    if user.mfa_enabled or not verify_totp(user, code):
        return None
    user.mfa_enabled = True
    user.save(update_fields=["mfa_enabled"])
    return regenerate_recovery_codes(user)


@transaction.atomic
def disable(user) -> None:
    user.mfa_enabled = False
    user.mfa_secret = ""
    user.mfa_last_step = 0
    user.save(update_fields=["mfa_enabled", "mfa_secret", "mfa_last_step"])
    user.mfa_recovery_codes.all().delete()


# ---------------------------------------------------------------------------
# Pending-login token: proves the password step passed, for 5 minutes only.
# It grants nothing by itself; it only lets the holder submit a 2FA code
# (or enrol, for users who must have 2FA but have not set it up yet).
# ---------------------------------------------------------------------------

PURPOSE_VERIFY = "verify"
PURPOSE_SETUP = "setup"


def make_pending_token(user, purpose: str) -> str:
    # Bind to the password hash so a password change invalidates the token.
    return signing.dumps(
        {"uid": user.pk, "p": purpose, "pw": user.password[-12:]}, salt=_PENDING_SALT
    )


def read_pending_token(token: str, purpose: str):
    from .models import User

    try:
        data = signing.loads(token or "", salt=_PENDING_SALT, max_age=PENDING_TOKEN_MAX_AGE)
    except signing.BadSignature:
        return None
    if data.get("p") != purpose:
        return None
    user = User.objects.filter(pk=data.get("uid"), is_active=True).first()
    if user is None or user.password[-12:] != data.get("pw"):
        return None
    return user
