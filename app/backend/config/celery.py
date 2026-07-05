import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("spimis")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    # Daily 07:00 (Asia/Dili): remind reviewers/authors about stalled proposals.
    "remind-stalled-proposals": {
        "task": "apps.proposals.tasks.remind_stalled_proposals",
        "schedule": crontab(hour=7, minute=0),
    },
    # Weekly Monday 07:00: email the indicator-progress digest to national planners.
    "weekly-progress-report": {
        "task": "apps.reporting.tasks.email_progress_report",
        "schedule": crontab(day_of_week=1, hour=7, minute=0),
    },
}
