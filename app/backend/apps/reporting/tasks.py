import csv
import io

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage

from .reports import REPORTS

User = get_user_model()

# National roles that receive the scheduled digest.
DIGEST_ROLES = ["mpie_planner", "system_admin"]


@shared_task
def email_progress_report():
    """Build the indicator-progress report and email it (CSV attached) to
    national planners — a scheduled report (Spec §8.12)."""
    recipients = [
        u for u in User.objects.filter(roles__code__in=DIGEST_ROLES).distinct() if u.email
    ]
    if not recipients:
        return 0

    report = REPORTS["indicators-progress"]
    rows = report.builder(recipients[0], {})  # national-scope user → all data

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(report.column_labels)
    for row in rows:
        writer.writerow(["" if row.get(k) is None else row.get(k) for k in report.column_keys])

    message = EmailMessage(
        subject="SPIMIS — Weekly Indicator Progress",
        body="Attached is the latest indicator progress report.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[u.email for u in recipients],
    )
    message.attach("indicators-progress.csv", buffer.getvalue(), "text/csv")
    message.send(fail_silently=True)
    return len(recipients)
