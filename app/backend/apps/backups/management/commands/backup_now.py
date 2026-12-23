from django.core.management.base import BaseCommand, CommandError

from apps.backups.models import Backup
from apps.backups.service import BackupError, run_backup


class Command(BaseCommand):
    help = "Take a backup now (database and documents), then verify it."

    def handle(self, *args, **options):
        try:
            backup = run_backup(Backup.Trigger.MANUAL)
        except BackupError as exc:
            raise CommandError(str(exc)) from exc
        if backup.status != Backup.Status.SUCCEEDED:
            raise CommandError(f"Backup {backup.name} failed: {backup.error}")
        if not backup.verify_ok:
            raise CommandError(f"Backup {backup.name} failed verification: {backup.verify_detail}")
        self.stdout.write(self.style.SUCCESS(
            f"Backup {backup.name}: database {backup.database_bytes:,} bytes, "
            f"{backup.document_count} documents ({backup.documents_copied} new). {backup.verify_detail}"
        ))
