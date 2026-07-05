from django.contrib.contenttypes.models import ContentType

from .models import Notification


def notify(
    recipients, title, message="", *, level="info", category="", url="", related=None, email=False
):
    """Create in-app notifications for one or more users and optionally email them.

    ``recipients`` may be a single user or an iterable of users. ``related`` is an
    optional model instance to link the notification to.
    Returns the list of created Notification objects.
    """
    if recipients is None:
        return []
    if not isinstance(recipients, list | tuple | set):
        recipients = [recipients]
    recipients = [u for u in recipients if u is not None]
    if not recipients:
        return []

    content_type = object_id = None
    if related is not None:
        content_type = ContentType.objects.get_for_model(related)
        object_id = related.pk

    notifications = Notification.objects.bulk_create(
        [
            Notification(
                recipient=user,
                title=title,
                message=message,
                level=level,
                category=category,
                url=url,
                content_type=content_type,
                object_id=object_id,
            )
            for user in recipients
        ]
    )

    if email:
        emails = [u.email for u in recipients if getattr(u, "email", "")]
        if emails:
            # Send off the request path via Celery. Imported lazily to avoid a
            # circular import (tasks → app → settings). Guarded so a broker
            # outage never breaks the in-app notification.
            from .tasks import send_notification_email

            try:
                send_notification_email.delay(emails, title, message)
            except Exception:
                pass

    return notifications
