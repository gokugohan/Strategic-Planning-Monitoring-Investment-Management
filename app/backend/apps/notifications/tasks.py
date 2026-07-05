from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task
def send_notification_email(recipient_emails, subject, message):
    """Send a notification email off the request path."""
    if not recipient_emails:
        return 0
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=recipient_emails,
        fail_silently=True,
    )
    return len(recipient_emails)
