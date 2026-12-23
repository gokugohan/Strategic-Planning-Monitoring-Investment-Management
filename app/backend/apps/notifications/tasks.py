from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMessage

# A mail server that is away for a moment: try again after 1, 2, 4… minutes.
RETRY = {
    "autoretry_for": (SMTPException, OSError),
    "retry_backoff": 60,
    "retry_backoff_max": 3600,
    "max_retries": 6,
}


@shared_task(**RETRY)
def send_notification_email(address, subject, message, attachment=None):
    """Send one e-mail to one person, so that nobody sees the others' addresses.
    ``attachment`` is (file name, text, MIME type)."""
    mail = EmailMessage(
        subject=subject, body=message, from_email=settings.DEFAULT_FROM_EMAIL, to=[address]
    )
    if attachment:
        mail.attach(*attachment)
    return mail.send()
