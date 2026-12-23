"""Web server settings; the comments say when to change them."""

import multiprocessing
import os

bind = "0.0.0.0:8000"
# About two per processor core. Each worker answers `threads` requests at once.
workers = int(os.environ.get("WEB_CONCURRENCY") or min(multiprocessing.cpu_count() * 2 + 1, 9))
threads = int(os.environ.get("WEB_THREADS", 4))
worker_class = "gthread"
# Long enough for large PDF reports and uploads on slow connections.
timeout = int(os.environ.get("WEB_TIMEOUT", 120))
graceful_timeout = 30
# Replace workers now and then, so that memory use stays level.
max_requests = 2000
max_requests_jitter = 200
worker_tmp_dir = "/dev/shm"
# Requests are logged by apps.common.logs.
accesslog = None
