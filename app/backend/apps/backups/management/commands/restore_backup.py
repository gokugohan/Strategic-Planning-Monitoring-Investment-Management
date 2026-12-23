from django.core.management.base import BaseCommand, CommandError

from apps.backups.service import (
    BackupError,
    check,
    index_from_disk,
    restore_database,
    restore_documents,
    root,
)


class Command(BaseCommand):
    help = (
        "Restore a backup. Stop the backend, worker and beat first when restoring "
        "over the live database. Use --into for a recovery drill into another database."
    )

    def add_arguments(self, parser):
        parser.add_argument("name", nargs="?", help="Backup name, e.g. spimis-20261223-013000")
        parser.add_argument("--list", action="store_true", help="List the backups on disk and stop.")
        parser.add_argument("--into", metavar="DATABASE", help="Restore into this database instead of the live one.")
        parser.add_argument("--create", action="store_true", help="Create the --into database first.")
        parser.add_argument("--skip-documents", action="store_true", help="Restore the database only.")
        parser.add_argument("--yes", action="store_true", help="Confirm replacing the live database.")

    def handle(self, *args, name=None, **opt):
        if opt["list"] or not name:
            runs = sorted((root() / "runs").glob("*/manifest.json"), reverse=True)
            for path in runs:
                ok, detail = check(path.parent.name)
                self.stdout.write(f"{path.parent.name}  {'OK ' if ok else 'BAD'}  {detail}")
            if not runs:
                self.stdout.write(f"No backups under {root()}.")
            return

        ok, detail = check(name)
        if not ok:
            raise CommandError(f"Backup {name} cannot be restored: {detail}")
        self.stdout.write(f"Backup {name} checked: {detail}")

        if not opt["into"] and not opt["yes"]:
            raise CommandError(
                "This replaces the live database with the backup. Stop the backend, worker "
                "and beat, then run again with --yes. For a drill, use --into <database> --create."
            )
        if opt["create"] and not opt["into"]:
            raise CommandError("--create only applies with --into.")

        log = self.stdout.write
        try:
            restore_database(name, into=opt["into"], create=opt["create"], log=log)
            # A drill leaves the live document store alone.
            if not opt["into"] and not opt["skip_documents"]:
                restore_documents(name, log=log)
        except BackupError as exc:
            raise CommandError(str(exc)) from exc

        if not opt["into"]:
            # The restored database lists only the backups that existed when it
            # was taken (its own run still "running"); re-list from disk.
            changed = index_from_disk()
            if changed:
                log(f"Backup list updated from disk: {', '.join(changed)}.")
        self.stdout.write(self.style.SUCCESS(f"Restored {name}" + (f" into {opt['into']}." if opt["into"] else ".")))
