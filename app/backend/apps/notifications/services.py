import logging
from collections import defaultdict

from django.contrib.contenttypes.models import ContentType

from .models import Notification
from .texts import render, storable, supported

logger = logging.getLogger(__name__)


def notify(
    recipients,
    title="",
    message="",
    *,
    template="",
    values=None,
    level="info",
    category="",
    url="",
    related=None,
    email=False,
):
    """Create in-app notifications for one or more users and optionally email them.

    Give a ``template`` from texts.py and its ``values``: each person is written
    to in their own language. ``title`` and ``message`` are for text that is not
    translated. ``recipients`` may be a single user or an iterable of users.
    ``related`` is an optional model instance to link the notification to.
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

    by_language = defaultdict(list)
    for user in recipients:
        by_language[supported(user.language)].append(user)

    values = storable(values or {})
    max_title = Notification._meta.get_field("title").max_length
    rows, emails = [], []
    for language, users in by_language.items():
        if template:
            title, message = render(template, values, language)
        rows += [
            Notification(
                recipient=user,
                title=title[:max_title],
                message=message,
                template=template,
                values=values,
                level=level,
                category=category,
                url=url,
                content_type=content_type,
                object_id=object_id,
            )
            for user in users
        ]
        emails.append(([u.email for u in users if u.email], title, message))
    notifications = Notification.objects.bulk_create(rows)

    if email:
        # Send off the request path via Celery. Imported lazily to avoid a
        # circular import (tasks → app → settings). Guarded so a broker
        # outage never breaks the in-app notification.
        from .tasks import send_notification_email

        for addresses, subject, body in emails:
            for address in addresses:
                try:
                    send_notification_email.delay(address, subject, body)
                except Exception:
                    logger.exception("An e-mail could not be handed to the task queue.")

    return notifications
