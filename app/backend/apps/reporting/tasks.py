import csv
import io
from collections import defaultdict

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage

from apps.notifications.texts import PROGRESS_COLUMNS, render, supported

from .reports import REPORTS

User = get_user_model()

# National roles that receive the scheduled digest.
DIGEST_ROLES = ["mpie_planner", "system_admin"]


@shared_task
def email_progress_report():
    """Build the indicator-progress report and email it (CSV attached) to
    national planners — a scheduled report (Spec §8.12)."""
    recipients = [
        u
        for u in User.objects.filter(is_active=True, roles__code__in=DIGEST_ROLES).distinct()
        if u.email
    ]
    if not recipients:
        return 0

    report = REPORTS["indicators-progress"]
    rows = report.builder(recipients[0], {})  # national-scope user → all data

    by_language = defaultdict(list)
    for user in recipients:
        by_language[supported(user.language)].append(user.email)

    for language, addresses in by_language.items():
        headings = PROGRESS_COLUMNS.get(language, {})
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(headings.get(key, label) for key, label in report.columns)
        for row in rows:
            writer.writerow(["" if row.get(k) is None else row.get(k) for k in report.column_keys])

        subject, body = render("weekly_progress", {}, language)
        message = EmailMessage(
            subject=subject, body=body, from_email=settings.DEFAULT_FROM_EMAIL, to=addresses
        )
        message.attach("indicators-progress.csv", buffer.getvalue(), "text/csv")
        message.send(fail_silently=True)
    return len(recipients)
