"""Automated backup and recovery: real pg_dump/pg_restore against the test
database, with a stand-in for the document store."""

from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from apps.backups import service
from apps.backups.models import Backup
from apps.notifications.models import Notification

pytestmark = pytest.mark.django_db(transaction=True)


class FakeStore:
    """Enough of the boto3 S3 client for the backup code."""

    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.bucket_exists = True

    def _missing(self):
        exc = Exception("missing")
        exc.response = {"Error": {"Code": "404"}}
        return exc

    def get_paginator(self, _):
        store = self
        return SimpleNamespace(paginate=lambda Bucket: [
            {"Contents": [{"Key": k, "Size": len(v)} for k, v in store.objects.items()]}
        ])

    def download_file(self, bucket, key, path):
        with open(path, "wb") as fh:
            fh.write(self.objects[key])

    def head_bucket(self, Bucket):
        if not self.bucket_exists:
            raise self._missing()

    def create_bucket(self, Bucket):
        self.bucket_exists = True

    def head_object(self, Bucket, Key):
        if Key not in self.objects:
            raise self._missing()

    def upload_file(self, path, bucket, key):
        with open(path, "rb") as fh:
            self.objects[key] = fh.read()


@pytest.fixture
def store(settings, tmp_path, monkeypatch):
    settings.BACKUP_DIR = str(tmp_path / "backups")
    fake = FakeStore({"documents/2026/a.pdf": b"%PDF a" * 50, "documents/2026/b.pdf": b"%PDF b"})
    monkeypatch.setattr(service, "_s3", lambda: fake)
    return fake


def test_backup_dumps_database_copies_documents_and_verifies(store, admin_user):
    backup = service.run_backup(Backup.Trigger.MANUAL, admin_user)
    assert backup.status == Backup.Status.SUCCEEDED, backup.error
    assert backup.verify_ok, backup.verify_detail
    assert (backup.document_count, backup.documents_copied) == (2, 2)
    manifest = service.read_manifest(backup.name)
    assert manifest["database"]["sha256"] == backup.database_sha256
    assert manifest["database"]["migrations"]["backups"] == "0001_initial"
    assert service.mirror_path("documents/2026/a.pdf").read_bytes() == store.objects["documents/2026/a.pdf"]

    # The next run copies only what is new.
    store.objects["documents/2026/c.pdf"] = b"%PDF c"
    later = service.run_backup()
    assert (later.document_count, later.documents_copied) == (3, 1)


def test_damage_is_detected(store):
    backup = service.run_backup()
    dump = service.run_dir(backup.name) / service.DUMP
    dump.write_bytes(dump.read_bytes()[:-10] + b"0123456789")
    ok, detail = service.check(backup.name)
    assert not ok and "checksum" in detail

    other = service.run_backup()
    service.mirror_path("documents/2026/b.pdf").unlink()
    ok, detail = service.check(other.name)
    assert not ok and "missing" in detail


def test_failed_backup_alerts_admins_and_leaves_no_files(store, admin_user, planner_user, monkeypatch):
    def broken(target):
        raise service.BackupError("pg_dump failed: connection refused")

    monkeypatch.setattr(service, "dump_database", broken)
    backup = service.run_backup()
    assert backup.status == Backup.Status.FAILED
    assert "connection refused" in backup.error
    assert not service.run_dir(backup.name).exists()
    alerted = set(Notification.objects.filter(category="backup").values_list("recipient__email", flat=True))
    assert alerted == {admin_user.email}  # administrators only


def test_one_backup_at_a_time(store):
    Backup.objects.create(name="spimis-running", started_at=timezone.now())
    with pytest.raises(service.BackupError, match="already running"):
        service.run_backup()
    # A run that never finished does not block forever.
    Backup.objects.filter(name="spimis-running").update(started_at=timezone.now() - timedelta(days=1))
    assert service.run_backup().status == Backup.Status.SUCCEEDED
    assert Backup.objects.get(name="spimis-running").status == Backup.Status.FAILED


def test_retention_keeps_daily_weekly_monthly():
    dili = ZoneInfo("Asia/Dili")
    start = datetime(2026, 12, 23, 1, 30, tzinfo=dili)
    runs = [SimpleNamespace(name=f"r{i}", started_at=start - timedelta(days=i)) for i in range(400)]
    keep = service.retained(runs, keep_daily=14, keep_weekly=8, keep_monthly=12, now=start)
    days = sorted(int(n[1:]) for n in keep)
    assert days[:14] == list(range(14))  # the last 14 days
    assert max(days) < 366  # nothing older than about a year
    assert 20 <= len(keep) <= 14 + 8 + 12
    assert service.retained([], 14, 8, 12) == set()

    # Several runs on one day: all from the last 24 hours are kept, older ones
    # only the newest of their day.
    same_day = [SimpleNamespace(name=f"h{h}", started_at=start - timedelta(hours=h)) for h in (0, 1, 5, 30, 31)]
    assert service.retained(same_day, 14, 0, 0, now=start) == {"h0", "h1", "h5", "h30"}


def test_prune_removes_expired_runs_and_their_files(store, settings):
    settings.BACKUP_KEEP_DAILY, settings.BACKUP_KEEP_WEEKLY, settings.BACKUP_KEEP_MONTHLY = 1, 0, 0
    first = service.run_backup()
    recent = service.run_backup()
    assert Backup.objects.get(pk=first.pk).status == Backup.Status.SUCCEEDED  # same day, < 24 h: kept
    Backup.objects.filter(pk__in=[first.pk, recent.pk]).update(started_at=timezone.now() - timedelta(days=3))
    second = service.run_backup()  # prunes at the end
    assert Backup.objects.get(pk=first.pk).status == Backup.Status.EXPIRED
    assert not service.run_dir(first.name).exists()
    assert service.run_dir(second.name).exists()


def test_unsafe_object_keys_are_refused():
    for key in ("../etc/passwd", "a/../../b", "/abs", "a//b", "a\\b", ""):
        with pytest.raises(service.BackupError):
            service.mirror_path(key)


def test_restore_documents_only_adds_missing_files(store):
    backup = service.run_backup()
    original = dict(store.objects)
    store.objects = {"documents/2026/b.pdf": b"newer content kept"}
    store.bucket_exists = False
    assert service.restore_documents(backup.name, client=store, log=lambda *_: None) == 1
    assert store.objects["documents/2026/a.pdf"] == original["documents/2026/a.pdf"]
    assert store.objects["documents/2026/b.pdf"] == b"newer content kept"  # never overwritten


def test_index_from_disk_relists_and_completes_runs(store):
    backup = service.run_backup()
    name = backup.name
    # As after restoring a dump taken during this run: the row says running...
    Backup.objects.filter(pk=backup.pk).update(status=Backup.Status.RUNNING, verify_ok=None)
    assert service.index_from_disk() == [name]
    assert Backup.objects.get(name=name).status == Backup.Status.SUCCEEDED
    # ...or the row is gone entirely.
    Backup.objects.all().delete()
    assert service.index_from_disk() == [name]
    row = Backup.objects.get(name=name)
    assert row.verify_ok and row.document_count == 2


def test_restore_into_a_separate_database(store):
    from django.db import connection

    from apps.organization.models import Ministry

    Ministry.objects.create(code="drill", name="Drill Ministry")
    backup = service.run_backup()
    target = connection.settings_dict["NAME"] + "_drill"
    env, args, _ = service._pg()
    service._run(["dropdb", *args, "--if-exists", target], env)
    try:
        service.restore_database(backup.name, into=target, create=True, log=lambda *_: None)
        out = service._run(
            ["psql", *args, "-d", target, "-tAc", "select name from organization_ministry where code='drill'"], env
        )
        assert out.strip() == "Drill Ministry"
    finally:
        service._run(["dropdb", *args, "--if-exists", target], env)


def test_api_is_for_system_admins(api_client, store, admin_user, planner_user, monkeypatch):
    from apps.backups import tasks

    started = []
    monkeypatch.setattr(tasks.manual_backup, "delay", lambda backup_id: started.append(backup_id))
    api_client.force_authenticate(planner_user)
    assert api_client.get("/api/admin/backups/").status_code == 403
    assert api_client.post("/api/admin/backups/run/").status_code == 403

    api_client.force_authenticate(admin_user)
    data = api_client.get("/api/admin/backups/").data
    assert data["health"]["ok"] is False and data["results"] == []
    assert data["policy"]["keep_daily"] == 14

    resp = api_client.post("/api/admin/backups/run/")
    assert resp.status_code == 202
    # Recorded as running at once, so the page shows it before the worker starts.
    queued = Backup.objects.get(pk=resp.data["id"])
    assert started == [queued.pk] and queued.status == Backup.Status.RUNNING
    assert api_client.get("/api/admin/backups/").data["health"]["running"] is True
    assert api_client.post("/api/admin/backups/run/").status_code == 409

    tasks.manual_backup(queued.pk)  # what the worker does
    resp = api_client.get("/api/admin/backups/")
    assert resp.data["health"]["ok"] is True
    assert resp.data["results"][0]["verify_ok"] is True
    assert resp.data["results"][0]["requested_by_name"] in (admin_user.full_name, admin_user.email)
    assert b"sha256" not in resp.content  # checksums stay server-side

    Backup.objects.create(name="spimis-busy", started_at=timezone.now())
    assert api_client.post("/api/admin/backups/run/").status_code == 409


def test_nightly_backup_reaches_the_scheduler():
    """What beat loads must include the backup, at a fixed time of day."""
    from celery.schedules import crontab
    from django_celery_beat.models import PeriodicTask
    from django_celery_beat.schedulers import DatabaseScheduler

    from config.celery import app

    app.loader.import_default_modules()
    schedule = app.conf.beat_schedule
    assert schedule["nightly-backup"]["task"] in app.tasks
    assert all(isinstance(entry["schedule"], crontab) for entry in schedule.values())

    DatabaseScheduler(app=app, lazy=True).update_from_dict(schedule)
    entry = PeriodicTask.objects.get(name="nightly-backup")
    assert entry.enabled and (entry.crontab.hour, entry.crontab.minute) == ("1", "30")
