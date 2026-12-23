from celery import shared_task
from django.conf import settings

from .models import Backup

# A large database can take a while to dump; allow more than the default task limit.
LIMIT = settings.BACKUP_TIMEOUT * 2 + 600


@shared_task(time_limit=LIMIT, soft_time_limit=LIMIT - 60)
def scheduled_backup():
    from .service import run_backup

    return run_backup(Backup.Trigger.SCHEDULED).name


@shared_task(time_limit=LIMIT, soft_time_limit=LIMIT - 60)
def manual_backup(backup_id):
    """Carry out a run the admin page has already recorded as running."""
    from .service import run_backup

    backup = Backup.objects.filter(pk=backup_id, status=Backup.Status.RUNNING).first()
    return run_backup(backup=backup).name if backup else None


@shared_task(time_limit=LIMIT)
def verify_backup(backup_id):
    from .service import verify

    backup = Backup.objects.get(pk=backup_id)
    return verify(backup).verify_ok
