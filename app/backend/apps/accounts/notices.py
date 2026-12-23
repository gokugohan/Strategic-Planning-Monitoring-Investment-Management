"""Tell people about changes to the protection of their account, so that they
notice when somebody else made them. In the portal and by e-mail."""

from django.core.cache import cache
from django.utils import timezone

from apps.notifications.services import notify


def security_notice(user, event: str) -> None:
    """``event`` is the end of a template name in notifications/texts.py."""
    if not user.is_active:
        return
    notify(
        user,
        template=f"security_{event}",
        values={"time": timezone.localtime().strftime("%d/%m/%Y %H:%M")},
        level="warning",
        category="security",
        url="/account?tab=security",
        email=True,
    )


def locked_notice(user) -> None:
    """Once a day at most: anyone can cause a lock by typing wrong passwords."""
    if cache.add(f"lock-notice:{user.pk}", True, 24 * 3600):
        security_notice(user, "locked")
