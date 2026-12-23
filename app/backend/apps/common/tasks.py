import time

from celery import shared_task
from django.core.cache import cache
from django.core.management import call_command

from .health import HEARTBEAT_KEY


@shared_task
def heartbeat():
    """Shows that the scheduler, the queue and a worker are all running."""
    cache.set(HEARTBEAT_KEY, time.time(), None)


@shared_task
def remove_expired_sessions():
    """Expired sign-in tokens and console sessions have no further use."""
    call_command("flushexpiredtokens")
    call_command("clearsessions")
