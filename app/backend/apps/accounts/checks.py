from django.conf import settings
from django.core.checks import Warning, register


@register()
def mfa_policy_check(app_configs, **kwargs):
    """Warn loudly when mandatory admin 2FA is switched off outside development."""
    if settings.MFA_REQUIRED_FOR_ADMINS or settings.DEBUG:
        return []
    return [
        Warning(
            "Two-factor authentication is NOT required for system administrators "
            "(MFA_REQUIRED_FOR_ADMINS=false).",
            hint="Admin accounts are protected by password only. Set "
            "MFA_REQUIRED_FOR_ADMINS=true on production servers.",
            id="spimis.W001",
        )
    ]
