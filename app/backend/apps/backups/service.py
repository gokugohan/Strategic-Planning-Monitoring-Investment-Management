"""Automated backup and recovery (TOR: automated backups, disaster recovery).

Everything lives under ``settings.BACKUP_DIR``:

    runs/<name>/database.dump   pg_dump, custom format (compressed)
    runs/<name>/manifest.json   checksum, migration state, document list
    documents/<key>             mirror of the document store

Stored documents are never overwritten (each version is a new object), so the
mirror only grows; each run copies the new files and records in its manifest
which files existed at that moment. A run is restorable from its own folder
plus the mirror.

BACKUP_DIR should sit on storage separate from the database and the document
store, ideally encrypted and copied off-site (see docs in the README).
"""

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.db.models import Q
from django.utils import timezone

from .models import Backup

MANIFEST_FORMAT = 1
DUMP = "database.dump"
MANIFEST = "manifest.json"


class BackupError(Exception):
    pass


# --- locations ---------------------------------------------------------------


def root() -> Path:
    return Path(settings.BACKUP_DIR)


def run_dir(name: str) -> Path:
    return root() / "runs" / name


def mirror_dir() -> Path:
    return root() / "documents"


def mirror_path(key: str) -> Path:
    """Local path of a stored object; refuses keys that could escape the mirror."""
    parts = key.split("/")
    if not key or "\\" in key or any(p in ("", ".", "..") for p in parts):
        raise BackupError(f"Unsafe object key: {key!r}")
    return mirror_dir().joinpath(*parts)


# --- helpers -----------------------------------------------------------------


def _pg():
    """Connection arguments for the client tools; the password goes in the
    environment, never on the command line."""
    db = connection.settings_dict
    env = {**os.environ, "PGPASSWORD": str(db.get("PASSWORD") or "")}
    args = ["-h", str(db.get("HOST") or "localhost"), "-p", str(db.get("PORT") or 5432), "-U", str(db["USER"])]
    return env, args, db["NAME"]


def _run(cmd, env=None, timeout=None) -> str:
    try:
        proc = subprocess.run(
            cmd, env=env, capture_output=True, text=True, timeout=timeout or settings.BACKUP_TIMEOUT
        )
    except FileNotFoundError as exc:
        raise BackupError(f"{cmd[0]} is not installed in this container.") from exc
    except subprocess.TimeoutExpired as exc:
        raise BackupError(f"{cmd[0]} did not finish within {exc.timeout} seconds.") from exc
    if proc.returncode != 0:
        raise BackupError(f"{cmd[0]} failed: {proc.stderr.strip()[-2000:]}")
    return proc.stdout


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _s3():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(s3={"addressing_style": settings.S3_ADDRESSING_STYLE}, retries={"max_attempts": 5}),
    )


def _is_missing(exc) -> bool:
    code = str(getattr(exc, "response", {}).get("Error", {}).get("Code", ""))
    return code in ("404", "NoSuchKey", "NoSuchBucket", "NotFound")


def _migration_state() -> dict:
    with connection.cursor() as cur:
        cur.execute("SELECT app, max(name) FROM django_migrations GROUP BY app ORDER BY app")
        return dict(cur.fetchall())


def _server_version() -> str:
    with connection.cursor() as cur:
        cur.execute("SHOW server_version")
        return cur.fetchone()[0]


def read_manifest(name: str) -> dict:
    path = run_dir(name) / MANIFEST
    if not path.exists():
        raise BackupError(f"Backup {name} has no manifest at {path}.")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict):
    tmp = path.with_name(path.name + ".partial")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# --- the backup itself ---------------------------------------------------------


def dump_database(target: Path):
    env, args, name = _pg()
    tmp = target.with_name(target.name + ".partial")
    _run(["pg_dump", *args, "-d", name, "-Fc", "--no-owner", "--no-privileges", "-f", str(tmp)], env)
    os.replace(tmp, target)


def copy_documents(client=None):
    """Copy objects not yet in the mirror. Returns (entries, newly_copied)."""
    client = client or _s3()
    entries, copied = [], 0
    try:
        pages = list(client.get_paginator("list_objects_v2").paginate(Bucket=settings.S3_BUCKET))
    except Exception as exc:  # botocore ClientError
        if _is_missing(exc):
            return [], 0  # no bucket yet: nothing uploaded so far
        raise
    for page in pages:
        for obj in page.get("Contents", []):
            key, size = obj["Key"], int(obj["Size"])
            local = mirror_path(key)
            if not (local.exists() and local.stat().st_size == size):
                local.parent.mkdir(parents=True, exist_ok=True)
                tmp = local.with_name(local.name + ".partial")
                client.download_file(settings.S3_BUCKET, key, str(tmp))
                os.replace(tmp, local)
                copied += 1
            entries.append({"key": key, "size": size})
    return entries, copied


def _admins():
    from apps.accounts.models import User

    return list(
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(roles__code="system_admin"))
        .distinct()
    )


def _alert(backup: Backup, template: str, detail: str):
    from apps.notifications.services import notify

    notify(
        _admins(), template=template, values={"name": backup.name, "detail": detail}, level="error", category="backup",
        url="/admin/backups", related=backup, email=True,
    )


def start_run(trigger=Backup.Trigger.SCHEDULED, user=None) -> Backup:
    """Record a new run as running, refusing if one is already under way."""
    now = timezone.now()
    stale = now - timedelta(seconds=settings.BACKUP_TIMEOUT * 2)
    if Backup.objects.filter(status=Backup.Status.RUNNING, started_at__gt=stale).exists():
        raise BackupError("A backup is already running.")
    Backup.objects.filter(status=Backup.Status.RUNNING, started_at__lte=stale).update(
        status=Backup.Status.FAILED, error="Interrupted: the run did not finish.", finished_at=now
    )
    name = base = "spimis-" + timezone.localtime(now).strftime("%Y%m%d-%H%M%S")
    n = 1
    while Backup.objects.filter(name=name).exists() or run_dir(name).exists():
        n += 1
        name = f"{base}-{n}"
    return Backup.objects.create(name=name, trigger=trigger, requested_by=user, started_at=now)


def run_backup(trigger=Backup.Trigger.SCHEDULED, user=None, backup: Backup | None = None) -> Backup:
    """Dump the database, copy new documents, write the manifest, verify, prune.
    ``backup`` is a run already recorded by ``start_run`` (the admin page)."""
    backup = backup or start_run(trigger, user)
    name, trigger, now = backup.name, backup.trigger, backup.started_at
    folder = run_dir(name)
    try:
        folder.mkdir(parents=True, exist_ok=False)
        dump_database(folder / DUMP)
        documents, copied = copy_documents()
        dump_bytes = (folder / DUMP).stat().st_size
        dump_sha = sha256_of(folder / DUMP)
        manifest = {
            "format": MANIFEST_FORMAT,
            "name": name,
            "created_at": now.isoformat(),
            "trigger": trigger,
            "database": {
                "file": DUMP,
                "bytes": dump_bytes,
                "sha256": dump_sha,
                "server_version": _server_version(),
                "migrations": _migration_state(),
            },
            "documents": {
                "bucket": settings.S3_BUCKET,
                "count": len(documents),
                "bytes": sum(d["size"] for d in documents),
                "files": documents,
            },
        }
        _write_json(folder / MANIFEST, manifest)
        backup.database_bytes = dump_bytes
        backup.database_sha256 = dump_sha
        backup.document_count = len(documents)
        backup.documents_bytes = manifest["documents"]["bytes"]
        backup.documents_copied = copied
        backup.status = Backup.Status.SUCCEEDED
        backup.finished_at = timezone.now()
        backup.save()
    except Exception as exc:
        shutil.rmtree(folder, ignore_errors=True)
        backup.status = Backup.Status.FAILED
        backup.error = str(exc)[:4000] or exc.__class__.__name__
        backup.finished_at = timezone.now()
        backup.save()
        _alert(backup, "backup_failed", backup.error)
        return backup

    verify(backup)
    if not backup.verify_ok:
        _alert(backup, "backup_unverified", backup.verify_detail)
    prune()
    return backup


# --- verification --------------------------------------------------------------


def check(name: str) -> tuple[bool, str]:
    """Is this backup complete and readable? Checks the dump's checksum, that
    pg_restore can read its table of contents, and that every document it lists
    is in the mirror with the right size."""
    try:
        manifest = read_manifest(name)
        dump = run_dir(name) / manifest["database"]["file"]
        if not dump.exists():
            return False, "The database dump is missing."
        if sha256_of(dump) != manifest["database"]["sha256"]:
            return False, "The database dump does not match its checksum (damaged or altered)."
        toc = _run(["pg_restore", "--list", str(dump)])
        entries = sum(1 for line in toc.splitlines() if line and not line.startswith(";"))
        if entries == 0:
            return False, "The database dump is empty."
        missing = [
            d["key"] for d in manifest["documents"]["files"]
            if not (mirror_path(d["key"]).exists() and mirror_path(d["key"]).stat().st_size == d["size"])
        ]
        if missing:
            return False, f"{len(missing)} document file(s) missing from the backup, e.g. {missing[0]}."
        return True, (
            f"Checksum matches; {entries} database objects readable; "
            f"{manifest['documents']['count']} documents present."
        )
    except BackupError as exc:
        return False, str(exc)


def verify(backup: Backup) -> Backup:
    ok, detail = check(backup.name)
    backup.verify_ok, backup.verify_detail, backup.verified_at = ok, detail, timezone.now()
    backup.save(update_fields=["verify_ok", "verify_detail", "verified_at"])
    return backup


# --- retention -----------------------------------------------------------------


def retained(backups, keep_daily, keep_weekly, keep_monthly, now=None) -> set:
    """Names to keep: every backup from the last 24 hours, plus the newest backup
    of each of the last ``keep_daily`` days, ``keep_weekly`` ISO weeks and
    ``keep_monthly`` months that have one. ``backups`` must be newest first."""
    now = now or timezone.now()
    keep = {b.name for b in backups if now - b.started_at < timedelta(hours=24)}
    for size, key in (
        (keep_daily, lambda d: d.date()),
        (keep_weekly, lambda d: d.isocalendar()[:2]),
        (keep_monthly, lambda d: (d.year, d.month)),
    ):
        seen = []
        for b in backups:
            k = key(timezone.localtime(b.started_at))
            if k not in seen:
                if len(seen) == size:
                    break
                seen.append(k)
                keep.add(b.name)
    return keep


def prune() -> list[str]:
    """Apply the retention policy; returns the names removed."""
    good = list(Backup.objects.filter(status=Backup.Status.SUCCEEDED, verify_ok=True).order_by("-started_at"))
    keep = retained(good, settings.BACKUP_KEEP_DAILY, settings.BACKUP_KEEP_WEEKLY, settings.BACKUP_KEEP_MONTHLY)
    # Unverified or failed runs older than the daily window go too.
    cutoff = timezone.now() - timedelta(days=settings.BACKUP_KEEP_DAILY)
    candidates = [b for b in good if b.name not in keep] + list(
        Backup.objects.filter(started_at__lt=cutoff)
        .exclude(status__in=[Backup.Status.EXPIRED, Backup.Status.RUNNING])
        .exclude(status=Backup.Status.SUCCEEDED, verify_ok=True)
    )
    removed = []
    for b in candidates:
        shutil.rmtree(run_dir(b.name), ignore_errors=True)
        b.status = Backup.Status.EXPIRED
        b.save(update_fields=["status"])
        removed.append(b.name)
    if removed:
        _prune_mirror()
    return removed


def _prune_mirror():
    """Remove mirrored documents no kept backup lists. Files copied in the last
    day are left alone, in case a run in progress has just copied them."""
    wanted = set()
    for manifest_path in (root() / "runs").glob(f"*/{MANIFEST}"):
        try:
            files = json.loads(manifest_path.read_text(encoding="utf-8"))["documents"]["files"]
        except (OSError, ValueError, KeyError):
            return  # unreadable manifest: do not risk deleting anything
        wanted.update(str(mirror_path(f["key"])) for f in files)
    recent = timezone.now().timestamp() - 86400
    for path in mirror_dir().rglob("*"):
        if path.is_file() and str(path) not in wanted and path.stat().st_mtime < recent:
            path.unlink()


# --- index -----------------------------------------------------------------------


def index_from_disk() -> list[str]:
    """Bring the index in line with the backups on disk, e.g. after restoring
    an older dump or on a freshly rebuilt server: add missing rows, and complete
    rows still marked running (a dump always contains its own run as running)."""
    changed = []
    rows = {b.name: b for b in Backup.objects.all()}
    for manifest_path in sorted((root() / "runs").glob(f"*/{MANIFEST}")):
        name = manifest_path.parent.name
        row = rows.get(name)
        if row is not None and row.status != Backup.Status.RUNNING:
            continue
        try:
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            started = datetime.fromisoformat(m["created_at"])
            values = dict(
                status=Backup.Status.SUCCEEDED, started_at=started, finished_at=started,
                database_bytes=m["database"]["bytes"], database_sha256=m["database"]["sha256"],
                document_count=m["documents"]["count"], documents_bytes=m["documents"]["bytes"],
            )
        except (OSError, ValueError, KeyError):
            continue
        if row is None:
            row = Backup.objects.create(name=name, trigger=m.get("trigger", Backup.Trigger.SCHEDULED), **values)
        else:
            for field, value in values.items():
                setattr(row, field, value)
            row.save()
        verify(row)
        changed.append(name)
    return changed


# --- recovery --------------------------------------------------------------------


def restore_database(name: str, into: str | None = None, create: bool = False, log=print):
    """Restore the dump into the configured database, or into ``into`` (a
    recovery drill that leaves the live database alone)."""
    manifest = read_manifest(name)
    dump = run_dir(name) / manifest["database"]["file"]
    env, args, live = _pg()
    target = into or live
    if create:
        log(f"Creating database {target} …")
        _run(["createdb", *args, "-T", "template0", target], env)
    connection.close()  # our own connection must not hold locks during the restore
    log(f"Restoring {name} into database {target} …")
    _apply_dump(dump, target, env, args)


# Settings newer pg_restore versions emit that older servers reject.
_NEWER_SETTINGS = (b"SET transaction_timeout",)


def _apply_dump(dump: Path, target: str, env, args):
    """pg_restore writes the SQL, psql applies it in one transaction and stops
    at the first error. Going through psql lets us drop the few settings a
    newer client emits that an older server does not know."""
    import tempfile

    with tempfile.TemporaryFile() as restore_err, tempfile.TemporaryFile() as psql_err:
        try:
            restore = subprocess.Popen(
                ["pg_restore", "--clean", "--if-exists", "--no-owner", "--no-privileges", "-f", "-", str(dump)],
                stdout=subprocess.PIPE, stderr=restore_err,
            )
            psql = subprocess.Popen(
                ["psql", *args, "-d", target, "--single-transaction", "-v", "ON_ERROR_STOP=1", "-q", "-X"],
                env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=psql_err,
            )
        except FileNotFoundError as exc:
            raise BackupError("pg_restore or psql is not installed in this container.") from exc
        try:
            for line in restore.stdout:
                if not line.startswith(_NEWER_SETTINGS):
                    psql.stdin.write(line)
        except BrokenPipeError:
            pass  # psql stopped on an error; reported below
        restore.stdout.close()
        restore_code = restore.wait(timeout=settings.BACKUP_TIMEOUT)
        if restore_code != 0:
            # Never let psql commit a partial restore: end it without closing its
            # input, so the open transaction is rolled back.
            psql.kill()
            psql.wait()
            restore_err.seek(0)
            raise BackupError(
                "pg_restore failed, nothing was changed: "
                + restore_err.read().decode(errors="replace").strip()[-2000:]
            )
        try:
            psql.stdin.close()
        except BrokenPipeError:
            pass
        if psql.wait(timeout=settings.BACKUP_TIMEOUT) != 0:
            psql_err.seek(0)
            raise BackupError(
                "Restore failed, nothing was changed: " + psql_err.read().decode(errors="replace").strip()[-2000:]
            )


def restore_documents(name: str, client=None, log=print) -> int:
    """Upload the documents listed in the manifest that the store is missing.
    Existing objects are never overwritten. Returns the number uploaded."""
    client = client or _s3()
    bucket = settings.S3_BUCKET
    try:
        client.head_bucket(Bucket=bucket)
    except Exception as exc:
        if not _is_missing(exc):
            raise
        log(f"Creating bucket {bucket} …")
        client.create_bucket(Bucket=bucket)
    uploaded = 0
    for f in read_manifest(name)["documents"]["files"]:
        try:
            client.head_object(Bucket=bucket, Key=f["key"])
            continue
        except Exception as exc:
            if not _is_missing(exc):
                raise
        client.upload_file(str(mirror_path(f["key"])), bucket, f["key"])
        uploaded += 1
    log(f"Documents: {uploaded} restored, the rest were already in place.")
    return uploaded
