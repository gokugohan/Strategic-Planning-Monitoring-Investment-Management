"""Is the system working? Used by the load balancer and by the admin page."""

import logging
import time

from django.conf import settings
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

logger = logging.getLogger(__name__)

HEARTBEAT_KEY = "worker-heartbeat"
HEARTBEAT_MAX_AGE = 15 * 60  # the task runs every 5 minutes


def database():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return ""


def redis():
    cache.set("health", "ok", 10)
    if cache.get("health") != "ok":
        raise RuntimeError("The value written was not read back.")
    return ""


def storage():
    default_storage.exists("health-check")
    return ""


def worker():
    beat = cache.get(HEARTBEAT_KEY)
    if beat is None or time.time() - beat > HEARTBEAT_MAX_AGE:
        raise RuntimeError("No scheduled task has run in the last 15 minutes.")
    return ""


def migrations():
    executor = MigrationExecutor(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        raise RuntimeError("The database is behind the program: run the migrations.")
    return ""


def email():
    if settings.EMAIL_BACKEND.endswith(("console.EmailBackend", "dummy.EmailBackend")):
        raise RuntimeError("No mail server is configured, so e-mails are not delivered.")
    return settings.EMAIL_HOST


ESSENTIAL = {"database": database, "redis": redis}
ALL = {**ESSENTIAL, "storage": storage, "worker": worker, "migrations": migrations, "email": email}


def run(checks) -> dict:
    """{name: {"ok": bool, "detail": str}}; a failure is logged in full."""
    results = {}
    for name, check in checks.items():
        try:
            results[name] = {"ok": True, "detail": check()}
        except Exception as exc:
            logger.warning("Health check failed: %s", name, exc_info=True)
            detail = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
            results[name] = {"ok": False, "detail": detail}
    return results
